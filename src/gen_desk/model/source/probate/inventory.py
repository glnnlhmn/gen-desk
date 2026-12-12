"""Path: src/gen_desk/model/source/probate/inventory.py

Estate appraisal inventory, vendue list, and administration accounting models.

Operational Role:
    Defines InventoryLineItem (single appraised chattel or real property row),
    ProbateLedgerEntry (single receipt, creditor claim paid, or heir distribution row),
    and EstateInventoryRecord (extending SourceRecord) for collection-wide estate
    inventories and administration accounts with flatten_items(),
    flatten_ledger_entries(), and guarded evolve() coercion.

Classes:
    InventoryLineItem: Single appraised real or personal property row.
    ProbateLedgerEntry: Single receipt, debt paid, or distribution row.
    EstateInventoryRecord: Collection-wide estate inventory or account record.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from typing import Any, ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.probate import EstatePropertyCategory, ProbateLedgerEntryKind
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
    "EstateInventoryRecord",
    "InventoryLineItem",
    "ProbateLedgerEntry",
]

_INVENTORY_CATEGORIES: frozenset[SourceRecordCategory] = frozenset(
    {
        SourceRecordCategory.PROBATE,
        SourceRecordCategory.LEGAL,
    }
)

_INVENTORY_RECORD_TYPES: frozenset[SourceRecordType] = frozenset(
    {
        SourceRecordType.ESTATE_INVENTORY,
        SourceRecordType.ADMINISTRATION_ACCOUNT,
        SourceRecordType.ORPHANS_COURT_ENTRY,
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


def _opt_float(val: float | int | None) -> float | None:
    """Convert an optional numeric value to float or return None."""
    return float(val) if val is not None else None


def _normalize_currency_code(raw: str) -> str:
    """Validate and uppercase a 3-letter alphabetic currency code."""
    clean = raw.strip().upper()
    if len(clean) != 3 or not clean.isalpha():
        raise ModelFormatError(f"Invalid currency_code '{raw}': must be 3 alphabetic letters.")
    return clean


def _coerce_items_tuple(
    items: Iterable[InventoryLineItem | dict[str, Any]] | None,
) -> tuple[InventoryLineItem, ...]:
    """Hydrate an optional sequence of InventoryLineItem objects or dicts into a tuple."""
    if not items:
        return ()
    return tuple(
        i if isinstance(i, InventoryLineItem) else InventoryLineItem.from_dict(i) for i in items
    )


def _coerce_ledger_tuple(
    entries: Iterable[ProbateLedgerEntry | dict[str, Any]] | None,
) -> tuple[ProbateLedgerEntry, ...]:
    """Hydrate an optional sequence of ProbateLedgerEntry objects or dicts into a tuple."""
    if not entries:
        return ()
    return tuple(
        e if isinstance(e, ProbateLedgerEntry) else ProbateLedgerEntry.from_dict(e) for e in entries
    )


def _validate_unique_line_numbers(
    rows: Iterable[InventoryLineItem | ProbateLedgerEntry],
    label: str,
) -> None:
    """Enforce unique 1-based line_number across inventory items or ledger entries."""
    seen: set[int] = set()
    for row in rows:
        if row.line_number in seen:
            raise ModelFormatError(
                f"Duplicate {label} line_number {row.line_number} within record."
            )
        seen.add(row.line_number)


def _validate_inventory_record_fields(record: EstateInventoryRecord) -> None:
    """Enforce category, record_type, required strings, currency, and unique lines."""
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

    clean_curr = _normalize_currency_code(record.currency_code)
    if clean_curr != record.currency_code:
        object.__setattr__(record, "currency_code", clean_curr)

    _validate_unique_line_numbers(record.items, "InventoryLineItem")
    _validate_unique_line_numbers(record.ledger_entries, "ProbateLedgerEntry")


def _validate_inventory_dict_payload(data: dict[str, Any]) -> None:
    """Validate required keys, audit structure, and list containers on raw dicts."""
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
            "EstateInventoryRecord requires source_id, source_urn, description, repository_id, "
            "audit, court_name, filing_locator, and decedent_name_raw."
        )
    if not isinstance(data.get("audit"), (AuditStamp, dict)):
        raise ModelFormatError("EstateInventoryRecord audit must be an AuditStamp or dictionary.")
    if not isinstance(data.get("items", []), (list, tuple)):
        raise ModelFormatError("EstateInventoryRecord 'items' must be a list or tuple.")
    if not isinstance(data.get("ledger_entries", []), (list, tuple)):
        raise ModelFormatError("EstateInventoryRecord 'ledger_entries' must be a list or tuple.")


_INVENTORY_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "source_urn": _resolve_probate_urn,
    "record_type": lambda v: coerce_model_enum(SourceRecordType, v, field_name="record_type"),
    "court_location_id": lambda v: coerce_optional_id(v, LocationID),
    "decedent_id": lambda v: coerce_optional_id(v, IndividualID),
    "parent_probate_source_id": lambda v: coerce_optional_id(v, SourceID),
    "date_appraised_or_accounted": lambda v: coerce_optional_event_date(
        v, "date_appraised_or_accounted"
    ),
    "total_appraised_value_numeric": _opt_float,
    "items": _coerce_items_tuple,
    "ledger_entries": _coerce_ledger_tuple,
}


# ==============================================================================
# 2. INVENTORY LINE ITEM & LEDGER ENTRY VALUE OBJECTS
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class InventoryLineItem(IntrospectableMixin):
    """Single appraised real or personal property row in an estate inventory."""

    line_number: int = Field(
        ...,
        ge=1,
        description="1-based line number on the appraisal schedule or vendue bill.",
    )
    item_description_raw: str = Field(
        ...,
        description="Verbatim description of the chattel, livestock, note, or real estate parcel.",
    )
    property_category: EstatePropertyCategory = Field(
        default=EstatePropertyCategory.OTHER,
        description="Taxonomic asset class (REAL_ESTATE, LIVESTOCK, HOUSEHOLD, TOOLS, NOTES_RECEIVABLE, CASH, OTHER).",
    )
    appraised_value_raw: str | None = Field(
        default=None,
        description="Verbatim appraised valuation string (e.g., '$145.00', '£42 10s 0d').",
    )
    appraised_value_numeric: float | None = Field(
        default=None,
        ge=0.0,
        description="Normalized decimal valuation for tabular summation.",
    )
    currency_code: str = Field(
        default="USD",
        description="Three-letter currency code (e.g., USD, GBP).",
    )
    remarks_raw: str | None = Field(
        default=None,
        description="Verbatim buyer name at vendue, condition note, or debtor reference.",
    )

    def __post_init__(self) -> None:
        """Enforce non-empty item description and normalized currency code."""
        clean_desc = self.item_description_raw.strip()
        if not clean_desc:
            raise ModelFormatError(
                "InventoryLineItem 'item_description_raw' cannot be empty or whitespace.",
                details={"line_number": self.line_number},
            )
        if clean_desc != self.item_description_raw:
            object.__setattr__(self, "item_description_raw", clean_desc)

        clean_curr = _normalize_currency_code(self.currency_code)
        if clean_curr != self.currency_code:
            object.__setattr__(self, "currency_code", clean_curr)

    @classmethod
    def create(
        cls,
        line_number: int,
        item_description_raw: str,
        property_category: EstatePropertyCategory | str = EstatePropertyCategory.OTHER,
        appraised_value_raw: str | None = None,
        appraised_value_numeric: float | int | None = None,
        currency_code: str = "USD",
        remarks_raw: str | None = None,
    ) -> InventoryLineItem:
        """Factory constructor instantiating a validated InventoryLineItem."""
        return cls(
            line_number=line_number,
            item_description_raw=item_description_raw,
            property_category=coerce_model_enum(
                EstatePropertyCategory, property_category, field_name="EstatePropertyCategory"
            ),
            appraised_value_raw=appraised_value_raw,
            appraised_value_numeric=_opt_float(appraised_value_numeric),
            currency_code=currency_code.strip().upper(),
            remarks_raw=remarks_raw,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize InventoryLineItem to a dictionary."""
        data: dict[str, Any] = {
            "line_number": self.line_number,
            "item_description_raw": self.item_description_raw,
            "property_category": self.property_category.value,
            "currency_code": self.currency_code,
        }
        if self.appraised_value_raw is not None:
            data["appraised_value_raw"] = self.appraised_value_raw
        if self.appraised_value_numeric is not None:
            data["appraised_value_numeric"] = self.appraised_value_numeric
        if self.remarks_raw is not None:
            data["remarks_raw"] = self.remarks_raw
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> InventoryLineItem:
        """Deserialize a dictionary payload into an InventoryLineItem."""
        if not isinstance(data, dict):
            raise ModelFormatError("InventoryLineItem payload must be a dictionary.")
        line_num = data.get("line_number")
        desc = data.get("item_description_raw")
        if line_num is None or desc is None:
            raise ModelFormatError(
                "InventoryLineItem requires 'line_number' and 'item_description_raw'."
            )
        return cls.create(
            line_number=int(line_num),
            item_description_raw=str(desc),
            property_category=data.get("property_category", EstatePropertyCategory.OTHER),
            appraised_value_raw=data.get("appraised_value_raw"),
            appraised_value_numeric=data.get("appraised_value_numeric"),
            currency_code=str(data.get("currency_code", "USD")),
            remarks_raw=data.get("remarks_raw"),
        )

    def to_json(self) -> str:
        """Serialize InventoryLineItem to a JSON formatted string."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> InventoryLineItem:
        """Deserialize a JSON string directly into an InventoryLineItem."""
        return cls.from_dict(parse_json_payload(payload, cls.__name__))

    def __str__(self) -> str:
        return f"Line {self.line_number}: {self.item_description_raw}"


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class ProbateLedgerEntry(IntrospectableMixin):
    """Single receipt, debt paid, expense, or heir distribution in an administration account."""

    line_number: int = Field(
        ...,
        ge=1,
        description="1-based entry sequence number in the administration or guardian account.",
    )
    party_name_raw: str = Field(
        ...,
        description="Verbatim name of the creditor, debtor, physician, undertaker, or distributee.",
    )
    entry_kind: ProbateLedgerEntryKind = Field(
        default=ProbateLedgerEntryKind.DEBT_PAID,
        description="Accounting line classification (RECEIPT, DEBT_PAID, EXPENSE, DISTRIBUTION).",
    )
    party_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID if linked to a person entity.",
    )
    purpose_raw: str | None = Field(
        default=None,
        description="Verbatim voucher description (e.g., 'Coffin and funeral', 'Distributive share').",
    )
    amount_raw: str | None = Field(
        default=None,
        description="Verbatim monetary amount string recorded in the account.",
    )
    amount_numeric: float | None = Field(
        default=None,
        ge=0.0,
        description="Normalized decimal amount for ledger reconciliation.",
    )

    def __post_init__(self) -> None:
        """Enforce non-empty party_name_raw hygiene."""
        clean_party = self.party_name_raw.strip()
        if not clean_party:
            raise ModelFormatError(
                "ProbateLedgerEntry 'party_name_raw' cannot be empty or whitespace.",
                details={"line_number": self.line_number},
            )
        if clean_party != self.party_name_raw:
            object.__setattr__(self, "party_name_raw", clean_party)

    @classmethod
    def create(
        cls,
        line_number: int,
        party_name_raw: str,
        entry_kind: ProbateLedgerEntryKind | str = ProbateLedgerEntryKind.DEBT_PAID,
        party_id: IndividualID | str | None = None,
        purpose_raw: str | None = None,
        amount_raw: str | None = None,
        amount_numeric: float | int | None = None,
    ) -> ProbateLedgerEntry:
        """Factory constructor instantiating a validated ProbateLedgerEntry."""
        return cls(
            line_number=line_number,
            party_name_raw=party_name_raw,
            entry_kind=coerce_model_enum(
                ProbateLedgerEntryKind, entry_kind, field_name="ProbateLedgerEntryKind"
            ),
            party_id=coerce_optional_id(party_id, IndividualID),
            purpose_raw=purpose_raw,
            amount_raw=amount_raw,
            amount_numeric=_opt_float(amount_numeric),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize ProbateLedgerEntry to a dictionary."""
        data: dict[str, Any] = {
            "line_number": self.line_number,
            "party_name_raw": self.party_name_raw,
            "entry_kind": self.entry_kind.value,
        }
        if self.party_id is not None:
            data["party_id"] = str(self.party_id)
        if self.purpose_raw is not None:
            data["purpose_raw"] = self.purpose_raw
        if self.amount_raw is not None:
            data["amount_raw"] = self.amount_raw
        if self.amount_numeric is not None:
            data["amount_numeric"] = self.amount_numeric
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ProbateLedgerEntry:
        """Deserialize a dictionary payload into a ProbateLedgerEntry."""
        if not isinstance(data, dict):
            raise ModelFormatError("ProbateLedgerEntry payload must be a dictionary.")
        line_num = data.get("line_number")
        party = data.get("party_name_raw")
        if line_num is None or party is None:
            raise ModelFormatError(
                "ProbateLedgerEntry requires 'line_number' and 'party_name_raw'."
            )
        return cls.create(
            line_number=int(line_num),
            party_name_raw=str(party),
            entry_kind=data.get("entry_kind", ProbateLedgerEntryKind.DEBT_PAID),
            party_id=data.get("party_id"),
            purpose_raw=data.get("purpose_raw"),
            amount_raw=data.get("amount_raw"),
            amount_numeric=data.get("amount_numeric"),
        )

    def to_json(self) -> str:
        """Serialize ProbateLedgerEntry to a JSON formatted string."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> ProbateLedgerEntry:
        """Deserialize a JSON string directly into a ProbateLedgerEntry."""
        return cls.from_dict(parse_json_payload(payload, cls.__name__))

    def __str__(self) -> str:
        return f"Line {self.line_number}: {self.party_name_raw} [{self.entry_kind.value}]"


# ==============================================================================
# 3. ESTATE INVENTORY RECORD DOMAIN MODEL
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class EstateInventoryRecord(SourceRecord):
    """Collection-wide estate appraisal inventory or administration accounting record."""

    record_category: SourceRecordCategory = Field(
        default=SourceRecordCategory.PROBATE,
        description="High-level archival domain category (PROBATE or LEGAL).",
    )
    record_type: SourceRecordType = Field(
        default=SourceRecordType.ESTATE_INVENTORY,
        description="Specific accounting classification (ESTATE_INVENTORY, ADMINISTRATION_ACCOUNT, ORPHANS_COURT_ENTRY).",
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
        description="Verbatim name of the decedent whose estate is appraised or settled.",
    )
    court_location_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the court's civil jurisdiction.",
    )
    estate_file_number: str | None = Field(
        default=None,
        description="Official probate estate packet or docket file number.",
    )
    book_and_page: str | None = Field(
        default=None,
        description="Recorded inventory/account book and page/folio reference.",
    )
    decedent_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID of the decedent.",
    )
    parent_probate_source_id: SourceID | None = Field(
        default=None,
        description="Optional foreign key linking back to the main ProbateRecord (will or letters).",
    )
    date_appraised_or_accounted: EventDate | None = Field(
        default=None,
        description="Date the inventory was sworn/appraised or the account was settled.",
    )
    appraisers_or_administrators: tuple[str, ...] = Field(
        default=(),
        description="Ordered tuple of sworn appraisers, executors, or administrators.",
    )
    total_appraised_value_raw: str | None = Field(
        default=None,
        description="Verbatim total valuation or account balance stated at the foot of the schedule.",
    )
    total_appraised_value_numeric: float | None = Field(
        default=None,
        ge=0.0,
        description="Normalized decimal total valuation.",
    )
    currency_code: str = Field(
        default="USD",
        description="Three-letter currency code (e.g., USD, GBP).",
    )
    items: tuple[InventoryLineItem, ...] = Field(
        default=(),
        description="Ordered tuple of appraised property items.",
    )
    ledger_entries: tuple[ProbateLedgerEntry, ...] = Field(
        default=(),
        description="Ordered tuple of administration receipts, debts paid, and heir distributions.",
    )

    ALLOWED_CATEGORIES: ClassVar[frozenset[SourceRecordCategory]] = _INVENTORY_CATEGORIES
    ALLOWED_RECORD_TYPES: ClassVar[frozenset[SourceRecordType]] = _INVENTORY_RECORD_TYPES

    def __post_init__(self) -> None:
        """Enforce category, record_type, required strings, currency, and line uniqueness."""
        super().__post_init__()
        _validate_inventory_record_fields(self)

    @property
    def item_count(self) -> int:
        """Return total number of appraised inventory line items."""
        return len(self.items)

    @property
    def ledger_entry_count(self) -> int:
        """Return total number of accounting ledger entries."""
        return len(self.ledger_entries)

    @property
    def computed_items_total(self) -> float:
        """Return the sum of non-null numeric valuations across items."""
        return sum(
            item.appraised_value_numeric
            for item in self.items
            if item.appraised_value_numeric is not None
        )

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce EstateInventoryRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _INVENTORY_EVOLVE_COERCERS.get(key)
            if coercer is not None:
                resolved[key] = coercer(val)
        return resolved

    def _header_context(self) -> dict[str, Any]:
        """Build shared estate header fields for tabular row flattening."""
        return {
            "source_id": str(self.source_id),
            "source_urn": str(self.source_urn),
            "record_category": self.record_category.value,
            "record_type": self.record_type.value,
            "court_name": self.court_name,
            "filing_locator": self.filing_locator,
            "decedent_name_raw": self.decedent_name_raw,
            "decedent_id": str(self.decedent_id) if self.decedent_id else None,
            "parent_probate_source_id": (
                str(self.parent_probate_source_id) if self.parent_probate_source_id else None
            ),
        }

    def flatten_items(self) -> tuple[dict[str, Any], ...]:
        """Flatten estate header context with each inventory item for tabular indexing."""
        header = self._header_context()
        return tuple({**header, **item.to_dict()} for item in self.items)

    def flatten_ledger_entries(self) -> tuple[dict[str, Any], ...]:
        """Flatten estate header context with each accounting ledger entry for FAN-club indexing."""
        header = self._header_context()
        return tuple({**header, **entry.to_dict()} for entry in self.ledger_entries)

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
        record_type: SourceRecordType | str = SourceRecordType.ESTATE_INVENTORY,
        court_location_id: LocationID | str | None = None,
        estate_file_number: str | None = None,
        book_and_page: str | None = None,
        decedent_id: IndividualID | str | None = None,
        parent_probate_source_id: SourceID | str | None = None,
        date_appraised_or_accounted: EventDate | dict[str, Any] | str | None = None,
        appraisers_or_administrators: Iterable[str] | None = None,
        total_appraised_value_raw: str | None = None,
        total_appraised_value_numeric: float | int | None = None,
        currency_code: str = "USD",
        items: Iterable[InventoryLineItem | dict[str, Any]] | None = None,
        ledger_entries: Iterable[ProbateLedgerEntry | dict[str, Any]] | None = None,
        audit: AuditStamp | None = None,
        media_ids: Iterable[MediaID | str] | None = None,
        associated_people: Iterable[AssociatedIndividual | dict[str, Any]] | None = None,
        tombstone: Tombstone[SourceID] | dict[str, Any] | None = None,
    ) -> EstateInventoryRecord:
        """Factory constructor instantiating a validated EstateInventoryRecord."""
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
            estate_file_number=estate_file_number,
            book_and_page=book_and_page,
            decedent_id=coerce_optional_id(decedent_id, IndividualID),
            parent_probate_source_id=coerce_optional_id(parent_probate_source_id, SourceID),
            date_appraised_or_accounted=coerce_optional_event_date(
                date_appraised_or_accounted, "date_appraised_or_accounted"
            ),
            appraisers_or_administrators=tuple(appraisers_or_administrators or ()),
            total_appraised_value_raw=total_appraised_value_raw,
            total_appraised_value_numeric=_opt_float(total_appraised_value_numeric),
            currency_code=currency_code.strip().upper(),
            items=_coerce_items_tuple(items),
            ledger_entries=_coerce_ledger_tuple(ledger_entries),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize EstateInventoryRecord to a dictionary."""
        data = super().to_dict()
        data["appraisers_or_administrators"] = list(self.appraisers_or_administrators)
        data["items"] = [i.to_dict() for i in self.items]
        data["ledger_entries"] = [e.to_dict() for e in self.ledger_entries]
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> EstateInventoryRecord:
        """Deserialize a dictionary payload into an EstateInventoryRecord."""
        if not isinstance(data, dict):
            raise ModelFormatError("EstateInventoryRecord payload must be a dictionary.")
        _validate_inventory_dict_payload(data)

        return cls.create(
            source_id=str(data["source_id"]),
            source_urn=str(data["source_urn"]),
            description=str(data["description"]),
            repository_id=str(data["repository_id"]),
            court_name=str(data["court_name"]),
            filing_locator=str(data["filing_locator"]),
            decedent_name_raw=str(data["decedent_name_raw"]),
            record_category=data.get("record_category", SourceRecordCategory.PROBATE),
            record_type=data.get("record_type", SourceRecordType.ESTATE_INVENTORY),
            court_location_id=data.get("court_location_id"),
            estate_file_number=data.get("estate_file_number"),
            book_and_page=data.get("book_and_page"),
            decedent_id=data.get("decedent_id"),
            parent_probate_source_id=data.get("parent_probate_source_id"),
            date_appraised_or_accounted=data.get("date_appraised_or_accounted"),
            appraisers_or_administrators=data.get("appraisers_or_administrators", []),
            total_appraised_value_raw=data.get("total_appraised_value_raw"),
            total_appraised_value_numeric=data.get("total_appraised_value_numeric"),
            currency_code=str(data.get("currency_code", "USD")),
            items=list(data.get("items", [])),
            ledger_entries=list(data.get("ledger_entries", [])),
            audit=AuditStamp.from_dict(data["audit"]),
            media_ids=data.get("media_ids", []),
            associated_people=data.get("associated_people", []),
            tombstone=data.get("tombstone"),
        )

    def __str__(self) -> str:
        return (
            f"EstateInventoryRecord [{self.record_type.value}] {self.decedent_name_raw} "
            f"({self.item_count} items, {self.ledger_entry_count} entries)"
        )
