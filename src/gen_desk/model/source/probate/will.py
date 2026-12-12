"""Path: src/gen_desk/model/source/probate/will.py

Last wills and testaments, codicils, letters testamentary/administration, and probate dockets.

Operational Role:
    Defines WillBequest (structured devise, legacy, or guardianship provision inside a
    testamentary instrument) and ProbateRecord (extending SourceRecord) to capture primary
    documentary evidence from wills, codicils, letters of administration/testamentary,
    Orphans' Court entries, and probate docket filings with guarded evolve() coercion.

Classes:
    WillBequest: Single structured devise, legacy, or guardianship clause.
    ProbateRecord: Primary archival record for wills, codicils, and probate filings.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from typing import Any, ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.probate import BequestType
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.core.types import URN_REGEXES
from gen_desk.model.atom.id import IndividualID, LocationID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.base._coerce import (
    coerce_model_enum,
    coerce_optional_id,
    parse_json_payload,
)
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.source import SourceRecord
from gen_desk.model.base.source._helpers import build_source_kwargs, coerce_optional_event_date
from gen_desk.model.base.tombstone import Tombstone

__version__ = "1.0.1+build.1"

__all__ = [
    "ProbateRecord",
    "WillBequest",
]

_PROBATE_CATEGORIES: frozenset[SourceRecordCategory] = frozenset(
    {
        SourceRecordCategory.PROBATE,
        SourceRecordCategory.LEGAL,
    }
)

_PROBATE_RECORD_TYPES: frozenset[SourceRecordType] = frozenset(
    {
        SourceRecordType.LAST_WILL_AND_TESTAMENT,
        SourceRecordType.CODICIL,
        SourceRecordType.LETTERS_TESTAMENTARY,
        SourceRecordType.LETTERS_ADMINISTRATION,
        SourceRecordType.ORPHANS_COURT_ENTRY,
        SourceRecordType.DOCKET_ENTRY,
    }
)

_WILL_URN_PATTERN: re.Pattern[str] = URN_REGEXES["WILL"]


# ==============================================================================
# 1. COERCION & VALIDATION HELPERS
# ==============================================================================


def _resolve_probate_urn(raw: ArchivalURN | str) -> ArchivalURN:
    """Coerce a raw URN string into ArchivalURN (URN:WILL:...) or SourceURN."""
    if isinstance(raw, ArchivalURN):
        return raw
    token = str(raw).strip()
    if token.startswith("URN:WILL:"):
        if not _WILL_URN_PATTERN.match(token):
            raise ModelFormatError(
                f"Invalid Probate URN syntax: '{token}'. "
                "Must match 'URN:WILL:<YEAR>:<JURISDICTION>:<LOCATOR>'."
            )
        return ArchivalURN(token)
    return ArchivalURN.parse(token)


def _coerce_bequests_tuple(
    bequests: Iterable[WillBequest | dict[str, Any]] | None,
) -> tuple[WillBequest, ...]:
    """Hydrate an optional sequence of WillBequest objects or dicts into a tuple."""
    if not bequests:
        return ()
    return tuple(b if isinstance(b, WillBequest) else WillBequest.from_dict(b) for b in bequests)


def _validate_probate_record_fields(record: ProbateRecord) -> None:
    """Enforce category, record_type, required strings, and unique bequest item_numbers."""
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
    for field_name in ("court_name", "filing_locator", "decedent_name_raw"):
        raw_val: str = getattr(record, field_name)
        cleaned = raw_val.strip()
        if not cleaned:
            raise ModelFormatError(f"{cls_name} '{field_name}' cannot be empty or whitespace.")
        if cleaned != raw_val:
            object.__setattr__(record, field_name, cleaned)

    seen_items: set[int] = set()
    for bequest in record.bequests:
        if bequest.item_number in seen_items:
            raise ModelFormatError(
                f"Duplicate WillBequest item_number {bequest.item_number} within probate record."
            )
        seen_items.add(bequest.item_number)


def _validate_probate_dict_payload(data: dict[str, Any]) -> None:
    """Validate required keys, audit structure, and bequests container on raw dicts."""
    required = (
        "source_id",
        "source_urn",
        "description",
        "repository_id",
        "audit",
        "court_name",
        "filing_locator",
        "decedent_name_raw",
    )
    if not all(data.get(key) for key in required):
        raise ModelFormatError(
            "ProbateRecord requires source_id, source_urn, description, repository_id, "
            "audit, court_name, filing_locator, and decedent_name_raw."
        )
    if not isinstance(data.get("audit"), (AuditStamp, dict)):
        raise ModelFormatError("ProbateRecord audit must be an AuditStamp or dictionary.")
    if not isinstance(data.get("bequests", []), (list, tuple)):
        raise ModelFormatError("ProbateRecord 'bequests' must be a list or tuple.")


_PROBATE_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "source_urn": _resolve_probate_urn,
    "record_type": lambda v: coerce_model_enum(SourceRecordType, v, field_name="record_type"),
    "court_location_id": lambda v: coerce_optional_id(v, LocationID),
    "decedent_id": lambda v: coerce_optional_id(v, IndividualID),
    "decedent_residence_id": lambda v: coerce_optional_id(v, LocationID),
    "date_written": lambda v: coerce_optional_event_date(v, "date_written"),
    "date_probated": lambda v: coerce_optional_event_date(v, "date_probated"),
    "date_letters_granted": lambda v: coerce_optional_event_date(v, "date_letters_granted"),
    "bequests": _coerce_bequests_tuple,
}


# ==============================================================================
# 2. WILL BEQUEST VALUE OBJECT
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class WillBequest(IntrospectableMixin):
    """Single structured devise, legacy, or guardianship clause in a will or codicil."""

    item_number: int = Field(
        ...,
        ge=1,
        description="1-based clause or item number within the testamentary instrument.",
    )
    beneficiary_name_raw: str = Field(
        ...,
        description="Verbatim name of the legatee, devisee, heir, or ward named in the clause.",
    )
    property_or_amount_raw: str = Field(
        ...,
        description="Verbatim bequest description, tract, chattel, or monetary legacy.",
    )
    beneficiary_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID of the beneficiary if linked.",
    )
    relationship_raw: str | None = Field(
        default=None,
        description="Verbatim kinship or status phrase (e.g., 'beloved wife', 'eldest son').",
    )
    bequest_type: BequestType = Field(
        default=BequestType.PERSONAL_PROPERTY,
        description="Classification of bequest (REAL_ESTATE, PERSONAL_PROPERTY, MONETARY, RESIDUARY, GUARDIANSHIP, OTHER).",
    )
    conditions_raw: str | None = Field(
        default=None,
        description="Verbatim life-estate, age-majority, or payment conditions attached to the gift.",
    )

    def __post_init__(self) -> None:
        """Enforce non-empty beneficiary and bequest description hygiene."""
        clean_ben = self.beneficiary_name_raw.strip()
        if not clean_ben:
            raise ModelFormatError(
                "WillBequest 'beneficiary_name_raw' cannot be empty or whitespace.",
                details={"item_number": self.item_number},
            )
        if clean_ben != self.beneficiary_name_raw:
            object.__setattr__(self, "beneficiary_name_raw", clean_ben)

        clean_prop = self.property_or_amount_raw.strip()
        if not clean_prop:
            raise ModelFormatError(
                "WillBequest 'property_or_amount_raw' cannot be empty or whitespace.",
                details={"item_number": self.item_number},
            )
        if clean_prop != self.property_or_amount_raw:
            object.__setattr__(self, "property_or_amount_raw", clean_prop)

    @classmethod
    def create(
        cls,
        item_number: int,
        beneficiary_name_raw: str,
        property_or_amount_raw: str,
        beneficiary_id: IndividualID | str | None = None,
        relationship_raw: str | None = None,
        bequest_type: BequestType | str = BequestType.PERSONAL_PROPERTY,
        conditions_raw: str | None = None,
    ) -> WillBequest:
        """Factory constructor instantiating a validated WillBequest."""
        return cls(
            item_number=item_number,
            beneficiary_name_raw=beneficiary_name_raw,
            property_or_amount_raw=property_or_amount_raw,
            beneficiary_id=coerce_optional_id(beneficiary_id, IndividualID),
            relationship_raw=relationship_raw,
            bequest_type=coerce_model_enum(BequestType, bequest_type, field_name="bequest_type"),
            conditions_raw=conditions_raw,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize WillBequest to a dictionary."""
        data: dict[str, Any] = {
            "item_number": self.item_number,
            "beneficiary_name_raw": self.beneficiary_name_raw,
            "property_or_amount_raw": self.property_or_amount_raw,
            "bequest_type": self.bequest_type.value,
        }
        if self.beneficiary_id is not None:
            data["beneficiary_id"] = str(self.beneficiary_id)
        if self.relationship_raw is not None:
            data["relationship_raw"] = self.relationship_raw
        if self.conditions_raw is not None:
            data["conditions_raw"] = self.conditions_raw
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> WillBequest:
        """Deserialize a dictionary payload into a WillBequest."""
        if not isinstance(data, dict):
            raise ModelFormatError("WillBequest payload must be a dictionary.")
        item_num = data.get("item_number")
        ben = data.get("beneficiary_name_raw")
        prop = data.get("property_or_amount_raw")
        if item_num is None or ben is None or prop is None:
            raise ModelFormatError(
                "WillBequest requires 'item_number', 'beneficiary_name_raw', "
                "and 'property_or_amount_raw'."
            )
        return cls.create(
            item_number=int(item_num),
            beneficiary_name_raw=str(ben),
            property_or_amount_raw=str(prop),
            beneficiary_id=data.get("beneficiary_id"),
            relationship_raw=data.get("relationship_raw"),
            bequest_type=data.get("bequest_type", BequestType.PERSONAL_PROPERTY),
            conditions_raw=data.get("conditions_raw"),
        )

    def to_json(self) -> str:
        """Serialize WillBequest to a JSON formatted string."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> WillBequest:
        """Deserialize a JSON string directly into a WillBequest."""
        return cls.from_dict(parse_json_payload(payload, cls.__name__))

    def __str__(self) -> str:
        return (
            f"Item {self.item_number}: {self.beneficiary_name_raw} ({self.property_or_amount_raw})"
        )


# ==============================================================================
# 3. PROBATE RECORD DOMAIN MODEL
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class ProbateRecord(SourceRecord):
    """Primary archival record documenting a will, codicil, letters, or probate court entry."""

    record_category: SourceRecordCategory = Field(
        default=SourceRecordCategory.PROBATE,
        description="High-level archival domain category (PROBATE or LEGAL).",
    )
    record_type: SourceRecordType = Field(
        default=SourceRecordType.LAST_WILL_AND_TESTAMENT,
        description="Specific probate instrument classification.",
    )
    court_name: str = Field(
        ...,
        description="Verbatim name of the Probate, Surrogate, or Orphans' Court.",
    )
    filing_locator: str = Field(
        ...,
        description="Primary archival filing call number, packet ID, or docket locator.",
    )
    decedent_name_raw: str = Field(
        ...,
        description="Verbatim name of the testator, intestate decedent, or minor ward.",
    )
    court_location_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the court's civil jurisdiction.",
    )
    register_or_clerk: str | None = Field(
        default=None,
        description="Name of the Register of Wills, Surrogate, or Probate Clerk.",
    )
    estate_file_number: str | None = Field(
        default=None,
        description="Official probate estate packet or docket file number.",
    )
    book_and_page: str | None = Field(
        default=None,
        description="Recorded will book, administration book, and page/folio reference.",
    )
    docket_term: str | None = Field(
        default=None,
        description="Court term or session designation (e.g., 'May Term 1874').",
    )
    decedent_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID of the decedent or testator.",
    )
    decedent_residence_raw: str | None = Field(
        default=None,
        description="Verbatim town, township, or county of residence stated in the instrument.",
    )
    decedent_residence_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the decedent's residence.",
    )
    decedent_condition_or_trade: str | None = Field(
        default=None,
        description="Verbatim occupation or marital/social condition (e.g., 'yeoman', 'widow').",
    )
    date_written: EventDate | None = Field(
        default=None,
        description="Date the will or codicil was signed and witnessed.",
    )
    date_probated: EventDate | None = Field(
        default=None,
        description="Date the will was proved and admitted to probate.",
    )
    date_letters_granted: EventDate | None = Field(
        default=None,
        description="Date letters testamentary, administration, or guardianship were issued.",
    )
    provisions_summary: str | None = Field(
        default=None,
        description="Narrative abstract of key testamentary dispositions, executors, and witnesses.",
    )
    bequests: tuple[WillBequest, ...] = Field(
        default=(),
        description="Optional ordered tuple of structured devise and legacy clauses.",
    )

    ALLOWED_CATEGORIES: ClassVar[frozenset[SourceRecordCategory]] = _PROBATE_CATEGORIES
    ALLOWED_RECORD_TYPES: ClassVar[frozenset[SourceRecordType]] = _PROBATE_RECORD_TYPES

    def __post_init__(self) -> None:
        """Enforce category, record_type, required strings, and unique bequest item_numbers."""
        super().__post_init__()
        _validate_probate_record_fields(self)

    @property
    def bequest_count(self) -> int:
        """Return the number of structured bequests recorded on this instrument."""
        return len(self.bequests)

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce ProbateRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _PROBATE_EVOLVE_COERCERS.get(key)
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
        filing_locator: str,
        decedent_name_raw: str,
        record_category: SourceRecordCategory | str = SourceRecordCategory.PROBATE,
        record_type: SourceRecordType | str = SourceRecordType.LAST_WILL_AND_TESTAMENT,
        court_location_id: LocationID | str | None = None,
        register_or_clerk: str | None = None,
        estate_file_number: str | None = None,
        book_and_page: str | None = None,
        docket_term: str | None = None,
        decedent_id: IndividualID | str | None = None,
        decedent_residence_raw: str | None = None,
        decedent_residence_id: LocationID | str | None = None,
        decedent_condition_or_trade: str | None = None,
        date_written: EventDate | dict[str, Any] | str | None = None,
        date_probated: EventDate | dict[str, Any] | str | None = None,
        date_letters_granted: EventDate | dict[str, Any] | str | None = None,
        provisions_summary: str | None = None,
        bequests: Iterable[WillBequest | dict[str, Any]] | None = None,
        audit: AuditStamp | None = None,
        media_ids: Iterable[MediaID | str] | None = None,
        associated_people: Iterable[AssociatedIndividual | dict[str, Any]] | None = None,
        tombstone: Tombstone[SourceID] | dict[str, Any] | None = None,
    ) -> ProbateRecord:
        """Factory constructor instantiating a validated ProbateRecord."""
        base_kwargs = build_source_kwargs(
            source_id=source_id,
            source_urn=_resolve_probate_urn(source_urn),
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
            filing_locator=filing_locator,
            decedent_name_raw=decedent_name_raw,
            court_location_id=coerce_optional_id(court_location_id, LocationID),
            register_or_clerk=register_or_clerk,
            estate_file_number=estate_file_number,
            book_and_page=book_and_page,
            docket_term=docket_term,
            decedent_id=coerce_optional_id(decedent_id, IndividualID),
            decedent_residence_raw=decedent_residence_raw,
            decedent_residence_id=coerce_optional_id(decedent_residence_id, LocationID),
            decedent_condition_or_trade=decedent_condition_or_trade,
            date_written=coerce_optional_event_date(date_written, "date_written"),
            date_probated=coerce_optional_event_date(date_probated, "date_probated"),
            date_letters_granted=coerce_optional_event_date(
                date_letters_granted, "date_letters_granted"
            ),
            provisions_summary=provisions_summary,
            bequests=_coerce_bequests_tuple(bequests),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize ProbateRecord to a dictionary."""
        data = super().to_dict()
        data["bequests"] = [b.to_dict() for b in self.bequests]
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ProbateRecord:
        """Deserialize a dictionary payload into a ProbateRecord."""
        if not isinstance(data, dict):
            raise ModelFormatError("ProbateRecord payload must be a dictionary.")
        _validate_probate_dict_payload(data)

        return cls.create(
            source_id=str(data["source_id"]),
            source_urn=str(data["source_urn"]),
            description=str(data["description"]),
            repository_id=str(data["repository_id"]),
            court_name=str(data["court_name"]),
            filing_locator=str(data["filing_locator"]),
            decedent_name_raw=str(data["decedent_name_raw"]),
            record_category=data.get("record_category", SourceRecordCategory.PROBATE),
            record_type=data.get("record_type", SourceRecordType.LAST_WILL_AND_TESTAMENT),
            court_location_id=data.get("court_location_id"),
            register_or_clerk=data.get("register_or_clerk"),
            estate_file_number=data.get("estate_file_number"),
            book_and_page=data.get("book_and_page"),
            docket_term=data.get("docket_term"),
            decedent_id=data.get("decedent_id"),
            decedent_residence_raw=data.get("decedent_residence_raw"),
            decedent_residence_id=data.get("decedent_residence_id"),
            decedent_condition_or_trade=data.get("decedent_condition_or_trade"),
            date_written=data.get("date_written"),
            date_probated=data.get("date_probated"),
            date_letters_granted=data.get("date_letters_granted"),
            provisions_summary=data.get("provisions_summary"),
            bequests=list(data.get("bequests", [])),
            audit=AuditStamp.from_dict(data["audit"]),
            media_ids=data.get("media_ids", []),
            associated_people=data.get("associated_people", []),
            tombstone=data.get("tombstone"),
        )

    def __str__(self) -> str:
        return f"ProbateRecord [{self.record_type.value}] {self.decedent_name_raw} ({self.filing_locator})"
