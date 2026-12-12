"""Path: tests/test_gen_desk/test_model/test_source/test_probate/test_probate_inventory.py

Atomized unit, regression, property-based, and invariant tests for
InventoryLineItem, ProbateLedgerEntry, and EstateInventoryRecord.

Operational Role:
    Exercises estate appraisal items, administration ledger entries,
    flatten_items() / flatten_ledger_entries() projections, guarded evolve()
    coercion, Hypothesis JSON round-trip invariants, runtime frozen
    immutability, and defensive deserialization boundaries.
"""

from __future__ import annotations

from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests.test_gen_desk.test_model.conftest import (
    SAMPLE_MEDIA_UUID_1,
    SAMPLE_SOURCE_UUID_1,
    SAMPLE_SOURCE_UUID_2,
    assert_model_frozen_attr,
)

from gen_desk.core.enums.probate import EstatePropertyCategory, ProbateLedgerEntryKind
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, LocationID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.probate import (
    EstateInventoryRecord,
    InventoryLineItem,
    ProbateLedgerEntry,
)

__version__ = "1.0.1+build.1"

_URN_WILL = "URN:WILL:1874:US_PA_CUMBERLAND:EST_INV_412"
_URN_SRC = "URN:SRC:1875:US_NH_MERRIMACK:ADMIN_ACCT_88"

_ST_TRIMMED_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=40,
).filter(lambda s: s == s.strip() and len(s) > 0)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end InventoryLineItem, ProbateLedgerEntry, and Record smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_estate_inventory_smoke_roundtrip(
    golden_audit: AuditStamp,
    sample_source_tombstone: Tombstone[SourceID],
    sample_source_associated_person: AssociatedIndividual,
) -> None:
    """Verify InventoryLineItem, ProbateLedgerEntry, and EstateInventoryRecord round-trip."""
    item1 = InventoryLineItem.create(
        line_number=1,
        item_description_raw="  One bay mare and harness  ",
        property_category="livestock",
        appraised_value_raw="$125.00",
        appraised_value_numeric=125.0,
        currency_code="usd",
        remarks_raw="Purchased by John Lehman at vendue",
    )
    item2 = InventoryLineItem.create(
        line_number=2,
        item_description_raw="Household furniture",
    )
    assert item1.item_description_raw == "One bay mare and harness"
    assert item1.currency_code == "USD"
    assert str(item1) == "Line 1: One bay mare and harness"
    assert InventoryLineItem.from_json(item1.to_json()) == item1
    assert InventoryLineItem.from_dict(item2.to_dict()) == item2

    entry1 = ProbateLedgerEntry.create(
        line_number=1,
        party_name_raw="  Waters Funeral Home  ",
        entry_kind="expense",
        party_id="IND-000030",
        purpose_raw="Coffin and burial expenses",
        amount_raw="$45.00",
        amount_numeric=45.0,
    )
    entry2 = ProbateLedgerEntry.create(
        line_number=2,
        party_name_raw="Sarah Lehman",
        entry_kind=ProbateLedgerEntryKind.DISTRIBUTION,
    )
    assert entry1.party_name_raw == "Waters Funeral Home"
    assert str(entry1) == "Line 1: Waters Funeral Home [EXPENSE]"
    assert ProbateLedgerEntry.from_json(entry1.to_json()) == entry1
    assert ProbateLedgerEntry.from_dict(entry2.to_dict()) == entry2

    rec = EstateInventoryRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_WILL,
        description="Inventory and Appraisement of Estate of Samuel Lehman.",
        repository_id="REP-000001",
        court_name="  Orphans' Court, Cumberland County, PA  ",
        filing_locator="  Estate Packet 412  ",
        decedent_name_raw="  Samuel Lehman  ",
        record_category="probate",
        record_type="estate_inventory",
        court_location_id="LOC-000001",
        estate_file_number="EST-1874-412",
        book_and_page="Inv. Book K, p. 88",
        decedent_id="IND-000001",
        parent_probate_source_id=SAMPLE_SOURCE_UUID_2,
        date_appraised_or_accounted="1874-05-12",
        appraisers_or_administrators=["Jacob Miller", "Henry Snyder"],
        total_appraised_value_raw="$125.00",
        total_appraised_value_numeric=125.0,
        currency_code="usd",
        items=[item1, item2],
        ledger_entries=[entry1, entry2],
        audit=golden_audit,
        media_ids=[SAMPLE_MEDIA_UUID_1],
        associated_people=[sample_source_associated_person],
        tombstone=sample_source_tombstone,
    )

    assert rec.court_name == "Orphans' Court, Cumberland County, PA"
    assert rec.filing_locator == "Estate Packet 412"
    assert rec.decedent_name_raw == "Samuel Lehman"
    assert rec.currency_code == "USD"
    assert rec.item_count == 2
    assert rec.ledger_entry_count == 2
    assert rec.computed_items_total == 125.0
    assert str(rec) == "EstateInventoryRecord [ESTATE_INVENTORY] Samuel Lehman (2 items, 2 entries)"

    assert len(rec.flatten_items()) == 2
    assert len(rec.flatten_ledger_entries()) == 2
    assert EstateInventoryRecord.from_dict(rec.to_dict()) == rec
    assert EstateInventoryRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Minimal round-trip, guarded evolve(), pre-typed payloads, and Hypothesis.
# ==============================================================================


@pytest.mark.unit
def test_estate_inventory_minimal_evolve_and_direct_objects(
    golden_audit: AuditStamp,
) -> None:
    """Verify minimal round-trip, guarded evolve() coercion, and direct object pass-through."""
    minimal = EstateInventoryRecord.create(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=_URN_SRC,
        description="Administration Account.",
        repository_id=RepositoryID("REP-000001"),
        court_name="Merrimack County Probate Court",
        filing_locator="Acct 88",
        decedent_name_raw="George Abbott",
        record_type=SourceRecordType.ADMINISTRATION_ACCOUNT,
        audit=golden_audit,
        media_ids=[MediaID(SAMPLE_MEDIA_UUID_1)],
    )
    assert EstateInventoryRecord.from_dict(minimal.to_dict()) == minimal

    evolved = minimal.evolve(
        court_location_id="LOC-000001",
        decedent_id="IND-000001",
        book_and_page="Book 12, p. 40",
        items=[{"line_number": 1, "item_description_raw": "Silver watch"}],
    )
    assert evolved is not minimal
    assert evolved.court_location_id == LocationID("LOC-000001")
    assert evolved.decedent_id == IndividualID("IND-000001")
    assert evolved.book_and_page == "Book 12, p. 40"
    assert evolved.item_count == 1

    # Direct ArchivalURN pass-through in create() and direct __post_init__ currency normalization.
    direct_urn_rec = EstateInventoryRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=ArchivalURN(_URN_WILL),
        description="Direct ArchivalURN check.",
        repository_id="REP-000001",
        court_name="Orphans' Court",
        filing_locator="Packet 412",
        decedent_name_raw="Samuel Lehman",
        audit=golden_audit,
    )
    assert direct_urn_rec.source_urn == ArchivalURN(_URN_WILL)

    direct_item = InventoryLineItem(
        line_number=1,
        item_description_raw="Brass clock",
        currency_code="gbp",
    )
    assert direct_item.currency_code == "GBP"

    direct = EstateInventoryRecord(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=ArchivalURN(_URN_WILL),
        description="Direct currency trim",
        repository_id=RepositoryID("REP-000001"),
        audit=golden_audit,
        court_name="Orphans' Court",
        filing_locator="Packet 412",
        decedent_name_raw="Samuel Lehman",
        currency_code="gbp",
    )
    assert direct.currency_code == "GBP"


@pytest.mark.unit
@given(desc=_ST_TRIMMED_TEXT)
def test_inventory_line_item_hypothesis_roundtrip_and_whitespace_idempotence(
    desc: str,
) -> None:
    """Verify Hypothesis-generated item descriptions normalize and round-trip via JSON."""
    item = InventoryLineItem.create(line_number=1, item_description_raw=f"  {desc}  ")
    assert item.item_description_raw == desc
    assert InventoryLineItem.from_json(item.to_json()) == item


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized value-object, duplicate-line, and record validation errors.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_inventory_value_objects_validation_and_serde_errors() -> None:
    """Verify InventoryLineItem and ProbateLedgerEntry reject invalid fields and payloads."""
    with pytest.raises(ModelFormatError, match="item_description_raw"):
        InventoryLineItem.create(line_number=1, item_description_raw="   ")

    with pytest.raises(ModelFormatError, match="Invalid currency_code"):
        InventoryLineItem(line_number=1, item_description_raw="Plow", currency_code="US1")

    with pytest.raises(ModelFormatError, match="payload must be a dictionary"):
        InventoryLineItem.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires 'line_number'"):
        InventoryLineItem.from_dict({})

    with pytest.raises(ModelFormatError, match="Failed to parse InventoryLineItem JSON"):
        InventoryLineItem.from_json("{bad")

    with pytest.raises(ModelFormatError, match="party_name_raw"):
        ProbateLedgerEntry.create(line_number=1, party_name_raw="   ")

    with pytest.raises(ModelFormatError, match="payload must be a dictionary"):
        ProbateLedgerEntry.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires 'line_number'"):
        ProbateLedgerEntry.from_dict({})

    with pytest.raises(ModelFormatError, match="Failed to parse ProbateLedgerEntry JSON"):
        ProbateLedgerEntry.from_json("{bad")


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "match_pattern"),
    [
        ({"source_urn": "URN:WILL:BAD"}, "Invalid Probate URN syntax"),
        ({"record_category": SourceRecordCategory.VITAL}, "requires record_category in"),
        ({"record_type": SourceRecordType.DEATH_CERTIFICATE}, "requires record_type in"),
        ({"court_name": "   "}, "court_name"),
        ({"filing_locator": "   "}, "filing_locator"),
        ({"decedent_name_raw": "   "}, "decedent_name_raw"),
        ({"currency_code": "12"}, "Invalid currency_code"),
        (
            {
                "items": [
                    {"line_number": 1, "item_description_raw": "A"},
                    {"line_number": 1, "item_description_raw": "B"},
                ]
            },
            "Duplicate InventoryLineItem line_number 1",
        ),
        (
            {
                "ledger_entries": [
                    {"line_number": 1, "party_name_raw": "A"},
                    {"line_number": 1, "party_name_raw": "B"},
                ]
            },
            "Duplicate ProbateLedgerEntry line_number 1",
        ),
    ],
    ids=[
        "invalid-will-urn",
        "invalid-category",
        "invalid-record-type",
        "blank-court",
        "blank-locator",
        "blank-decedent",
        "invalid-currency",
        "duplicate-item-line",
        "duplicate-ledger-line",
    ],
)
def test_estate_inventory_create_validation_errors(
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify EstateInventoryRecord.create rejects invalid URNs, enums, strings, and duplicates."""
    base_args: dict[str, Any] = {
        "source_id": SAMPLE_SOURCE_UUID_1,
        "source_urn": _URN_SRC,
        "description": "Validation check",
        "repository_id": "REP-000001",
        "court_name": "Probate Court",
        "filing_locator": "Acct 88",
        "decedent_name_raw": "George Abbott",
    }
    base_args.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        EstateInventoryRecord.create(**base_args)


@pytest.mark.unit
@pytest.mark.regression
def test_estate_inventory_from_dict_error_branches(
    golden_audit: AuditStamp,
) -> None:
    """Verify EstateInventoryRecord.from_dict rejects non-dicts, missing keys, and bad fields."""
    minimal = EstateInventoryRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_SRC,
        description="Baseline payload",
        repository_id="REP-000001",
        court_name="Probate Court",
        filing_locator="Acct 88",
        decedent_name_raw="George Abbott",
        audit=golden_audit,
    )
    base_dict = minimal.to_dict()

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        EstateInventoryRecord.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id"):
        EstateInventoryRecord.from_dict({"source_id": SAMPLE_SOURCE_UUID_1})

    with pytest.raises(ModelFormatError, match="'items' must be a list or tuple"):
        EstateInventoryRecord.from_dict({**base_dict, "items": "bad"})

    with pytest.raises(ModelFormatError, match="'ledger_entries' must be a list or tuple"):
        EstateInventoryRecord.from_dict({**base_dict, "ledger_entries": "bad"})

    with pytest.raises(ModelFormatError, match="audit must be an AuditStamp or dictionary"):
        EstateInventoryRecord.from_dict({**base_dict, "audit": "bad"})


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on EstateInventoryRecord/items.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_estate_inventory_runtime_immutability(
    golden_audit: AuditStamp,
) -> None:
    """Verify InventoryLineItem, ProbateLedgerEntry, and EstateInventoryRecord are frozen."""
    item = InventoryLineItem.create(
        line_number=1,
        item_description_raw="Plow",
        property_category=EstatePropertyCategory.TOOLS,
    )
    assert_model_frozen_attr(item, "item_description_raw", "Mutated Item")

    entry = ProbateLedgerEntry.create(line_number=1, party_name_raw="Creditor")
    assert_model_frozen_attr(entry, "party_name_raw", "Mutated Party")

    rec = EstateInventoryRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_SRC,
        description="Immutability check",
        repository_id="REP-000001",
        court_name="Probate Court",
        filing_locator="Acct 88",
        decedent_name_raw="George Abbott",
        audit=golden_audit,
    )
    assert_model_frozen_attr(rec, "decedent_name_raw", "Mutated Decedent")
    assert_model_frozen_attr(rec, "source_id", SourceID(SAMPLE_SOURCE_UUID_1))
