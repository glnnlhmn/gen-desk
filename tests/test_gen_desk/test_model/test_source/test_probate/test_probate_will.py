"""Path: tests/test_gen_desk/test_model/test_source/test_probate/test_probate_will.py

Atomized unit, regression, property-based, and invariant tests for WillBequest
and ProbateRecord.

Operational Role:
    Exercises WillBequest and ProbateRecord creation, URN:WILL and URN:SRC
    resolution, BequestType parsing, guarded evolve() coercion, Hypothesis JSON
    round-trip invariants, runtime frozen immutability, and defensive
    deserialization boundaries.
"""

from __future__ import annotations

from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests.test_gen_desk.test_model.conftest import (
    SAMPLE_MEDIA_UUID_1,
    SAMPLE_SOURCE_UUID_1,
    assert_model_frozen_attr,
)

from gen_desk.core.enums.probate import BequestType
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, LocationID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.probate import ProbateRecord, WillBequest

__version__ = "1.0.1+build.1"

_URN_WILL = "URN:WILL:1874:US_PA_CUMBERLAND:WILL_BOOK_P_P142"
_URN_SRC = "URN:SRC:1876:US_NH_MERRIMACK:PROBATE_DOCKET_19"

_ST_TRIMMED_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=40,
).filter(lambda s: s == s.strip() and len(s) > 0)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end WillBequest and ProbateRecord creation and round-trip smoke.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_probate_will_and_bequest_smoke_roundtrip(
    golden_audit: AuditStamp,
    sample_source_tombstone: Tombstone[SourceID],
    sample_source_associated_person: AssociatedIndividual,
) -> None:
    """Verify WillBequest and ProbateRecord full metadata and dict/JSON serialization."""
    b1 = WillBequest.create(
        item_number=1,
        beneficiary_name_raw="  Sarah Lehman  ",
        property_or_amount_raw="  Homestead farm of 120 acres  ",
        beneficiary_id="IND-000002",
        relationship_raw="beloved wife",
        bequest_type="real_estate",
        conditions_raw="for and during her natural life",
    )
    b2 = WillBequest.create(
        item_number=2,
        beneficiary_name_raw="John Lehman",
        property_or_amount_raw="$500.00",
        bequest_type=BequestType.MONETARY,
    )
    assert b1.beneficiary_name_raw == "Sarah Lehman"
    assert b1.property_or_amount_raw == "Homestead farm of 120 acres"
    assert str(b1) == "Item 1: Sarah Lehman (Homestead farm of 120 acres)"
    assert WillBequest.from_json(b1.to_json()) == b1
    assert WillBequest.from_dict(b2.to_dict()) == b2

    rec = ProbateRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_WILL,
        description="Last Will and Testament of Samuel Lehman, Hopewell Township, PA.",
        repository_id="REP-000001",
        court_name="  Orphans' Court, Cumberland County, PA  ",
        filing_locator="  Will Book P, p. 142  ",
        decedent_name_raw="  Samuel Lehman  ",
        record_category="probate",
        record_type="last_will_and_testament",
        court_location_id="LOC-000001",
        register_or_clerk="J. M. Wallace, Register",
        estate_file_number="EST-1874-412",
        book_and_page="Will Book P, p. 142",
        docket_term="May Term 1874",
        decedent_id="IND-000001",
        decedent_residence_raw="Hopewell Township, Cumberland County, PA",
        decedent_residence_id="LOC-000001",
        decedent_condition_or_trade="yeoman",
        date_written="1873-11-10",
        date_probated="1874-05-04",
        date_letters_granted="1874-05-06",
        provisions_summary="Devises homestead to wife Sarah for life, remainder to son John.",
        bequests=[b1, b2],
        audit=golden_audit,
        media_ids=[SAMPLE_MEDIA_UUID_1],
        associated_people=[sample_source_associated_person],
        tombstone=sample_source_tombstone,
    )

    assert rec.court_name == "Orphans' Court, Cumberland County, PA"
    assert rec.filing_locator == "Will Book P, p. 142"
    assert rec.decedent_name_raw == "Samuel Lehman"
    assert rec.bequest_count == 2
    assert str(rec) == "ProbateRecord [LAST_WILL_AND_TESTAMENT] Samuel Lehman (Will Book P, p. 142)"

    assert ProbateRecord.from_dict(rec.to_dict()) == rec
    assert ProbateRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Minimal round-trip, guarded evolve(), pre-typed payloads, and Hypothesis.
# ==============================================================================


@pytest.mark.unit
def test_probate_will_minimal_evolve_and_direct_objects(
    golden_audit: AuditStamp,
) -> None:
    """Verify minimal round-trip, guarded evolve() coercion, and direct object pass-through."""
    minimal = ProbateRecord.create(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=_URN_SRC,
        description="Letters of Administration.",
        repository_id=RepositoryID("REP-000001"),
        court_name="Merrimack County Probate Court",
        filing_locator="Docket 19",
        decedent_name_raw="George Abbott",
        record_type=SourceRecordType.LETTERS_ADMINISTRATION,
        audit=golden_audit,
        media_ids=[MediaID(SAMPLE_MEDIA_UUID_1)],
    )
    assert minimal.bequest_count == 0
    assert ProbateRecord.from_dict(minimal.to_dict()) == minimal

    evolved = minimal.evolve(
        court_location_id="LOC-000001",
        decedent_id="IND-000001",
        docket_term="June Term 1876",
        date_probated="1876-06-15",
        bequests=[
            {
                "item_number": 1,
                "beneficiary_name_raw": "Mary Abbott",
                "property_or_amount_raw": "Residuary estate",
            }
        ],
    )
    assert evolved is not minimal
    assert evolved.court_location_id == LocationID("LOC-000001")
    assert evolved.decedent_id == IndividualID("IND-000001")
    assert evolved.docket_term == "June Term 1876"
    assert evolved.bequest_count == 1

    direct_urn_rec = ProbateRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=ArchivalURN(_URN_WILL),
        description="Direct ArchivalURN check.",
        repository_id="REP-000001",
        court_name="Orphans' Court",
        filing_locator="Will Book P, p. 142",
        decedent_name_raw="Samuel Lehman",
        audit=golden_audit,
    )
    direct_payload: dict[str, Any] = {
        **direct_urn_rec.to_dict(),
        "audit": golden_audit,
    }
    assert ProbateRecord.from_dict(direct_payload) == direct_urn_rec


@pytest.mark.unit
@given(
    beneficiary=_ST_TRIMMED_TEXT,
    prop_raw=_ST_TRIMMED_TEXT,
)
def test_will_bequest_hypothesis_roundtrip_and_whitespace_idempotence(
    beneficiary: str,
    prop_raw: str,
) -> None:
    """Verify Hypothesis-generated bequest strings normalize and round-trip via JSON."""
    b = WillBequest.create(
        item_number=1,
        beneficiary_name_raw=f"  {beneficiary}  ",
        property_or_amount_raw=f"  {prop_raw}  ",
    )
    assert b.beneficiary_name_raw == beneficiary
    assert b.property_or_amount_raw == prop_raw
    assert WillBequest.from_json(b.to_json()) == b


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized bequest, duplicate item_number, and record validation errors.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_will_bequest_validation_and_serde_errors() -> None:
    """Verify WillBequest rejects blank strings, bad enums, and malformed payloads."""
    with pytest.raises(ModelFormatError, match="beneficiary_name_raw"):
        WillBequest.create(item_number=1, beneficiary_name_raw="   ", property_or_amount_raw="$5")

    with pytest.raises(ModelFormatError, match="property_or_amount_raw"):
        WillBequest.create(item_number=1, beneficiary_name_raw="John", property_or_amount_raw="   ")

    with pytest.raises(ModelFormatError, match="Invalid BequestType"):
        WillBequest.create(
            item_number=1,
            beneficiary_name_raw="John",
            property_or_amount_raw="$5",
            bequest_type="BAD_TYPE",
        )

    with pytest.raises(ModelFormatError, match="payload must be a dictionary"):
        WillBequest.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires 'item_number'"):
        WillBequest.from_dict({})

    with pytest.raises(ModelFormatError, match="Failed to parse WillBequest JSON"):
        WillBequest.from_json("{bad")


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
        (
            {
                "bequests": [
                    {
                        "item_number": 1,
                        "beneficiary_name_raw": "A",
                        "property_or_amount_raw": "$1",
                    },
                    {
                        "item_number": 1,
                        "beneficiary_name_raw": "B",
                        "property_or_amount_raw": "$2",
                    },
                ]
            },
            "Duplicate WillBequest item_number 1",
        ),
    ],
    ids=[
        "invalid-will-urn",
        "invalid-category",
        "invalid-record-type",
        "blank-court",
        "blank-locator",
        "blank-decedent",
        "duplicate-bequest-item",
    ],
)
def test_probate_record_create_validation_errors(
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify ProbateRecord.create rejects invalid URNs, enums, strings, and duplicate items."""
    base_args: dict[str, Any] = {
        "source_id": SAMPLE_SOURCE_UUID_1,
        "source_urn": _URN_SRC,
        "description": "Validation check",
        "repository_id": "REP-000001",
        "court_name": "Probate Court",
        "filing_locator": "Docket 19",
        "decedent_name_raw": "George Abbott",
    }
    base_args.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        ProbateRecord.create(**base_args)


@pytest.mark.unit
@pytest.mark.regression
def test_probate_record_from_dict_error_branches(
    golden_audit: AuditStamp,
) -> None:
    """Verify ProbateRecord.from_dict rejects non-dicts, missing keys, and bad fields."""
    minimal = ProbateRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_SRC,
        description="Baseline payload",
        repository_id="REP-000001",
        court_name="Probate Court",
        filing_locator="Docket 19",
        decedent_name_raw="George Abbott",
        audit=golden_audit,
    )
    base_dict = minimal.to_dict()

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        ProbateRecord.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id"):
        ProbateRecord.from_dict({"source_id": SAMPLE_SOURCE_UUID_1})

    with pytest.raises(ModelFormatError, match="'bequests' must be a list or tuple"):
        ProbateRecord.from_dict({**base_dict, "bequests": "bad"})

    with pytest.raises(ModelFormatError, match="audit must be an AuditStamp or dictionary"):
        ProbateRecord.from_dict({**base_dict, "audit": "bad"})


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on WillBequest and ProbateRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_probate_record_runtime_immutability(
    golden_audit: AuditStamp,
) -> None:
    """Verify WillBequest and ProbateRecord reject runtime attribute mutation."""
    b = WillBequest.create(
        item_number=1,
        beneficiary_name_raw="John",
        property_or_amount_raw="$5",
    )
    assert_model_frozen_attr(b, "beneficiary_name_raw", "Mutated Beneficiary")

    rec = ProbateRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_SRC,
        description="Immutability check",
        repository_id="REP-000001",
        court_name="Probate Court",
        filing_locator="Docket 19",
        decedent_name_raw="George Abbott",
        audit=golden_audit,
    )
    assert_model_frozen_attr(rec, "decedent_name_raw", "Mutated Decedent")
    assert_model_frozen_attr(rec, "source_id", SourceID(SAMPLE_SOURCE_UUID_1))
