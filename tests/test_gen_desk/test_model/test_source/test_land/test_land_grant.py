"""Path: tests/test_gen_desk/test_model/test_source/test_land/test_land_grant.py

Atomized unit, regression, property-based, and invariant tests for LandGrantRecord.

Operational Role:
    Exercises LandGrantRecord creation, URN:LAND and URN:SRC resolution,
    LandGrantBasis parsing, guarded evolve() coercion, Hypothesis JSON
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

from gen_desk.core.enums.land import LandGrantBasis
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, LocationID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.land import LandGrantRecord, LandParcel

__version__ = "1.0.1+build.1"

_URN_LAND = "URN:LAND:1854:US_IA_DESMOINES:GLO_PAT_1402"
_URN_SRC = "URN:SRC:1792:US_PA_CUMBERLAND:WARRANT_88"

_ST_TRIMMED_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=40,
).filter(lambda s: s == s.strip() and len(s) > 0)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end LandGrantRecord creation and round-trip smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_land_grant_record_smoke_roundtrip(
    golden_audit: AuditStamp,
    sample_source_tombstone: Tombstone[SourceID],
    sample_source_associated_person: AssociatedIndividual,
) -> None:
    """Verify LandGrantRecord full metadata and dict/JSON serialization."""
    parcel = LandParcel.create(
        location_raw="NE 1/4 Sec 12, Twp 78N, Rge 24W, Polk County, IA",
        location_id="LOC-000044",
        acreage_raw="160 acres",
        acreage_numeric=160.0,
    )

    rec = LandGrantRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_LAND,
        description="Federal GLO Bounty Land Patent to Glenn Lehman.",
        repository_id="REP-000001",
        issuing_authority="  United States General Land Office  ",
        instrument_locator="  GLO Patent Vol. 14, p. 202  ",
        patentee_name_raw="  Glenn Lehman  ",
        parcel=parcel,
        record_category="land",
        record_type="patent",
        land_office_raw="Fort Des Moines Land Office",
        office_location_id="LOC-000044",
        patent_or_warrant_number="PAT-1402",
        certificate_or_entry_number="CERT-882",
        grant_basis="bounty_land",
        military_service_reference="War of 1812, Act of 1850",
        patentee_id="IND-000001",
        assignee_name_raw="Josiah Bartlett",
        assignee_id="IND-000099",
        surveyor_or_chain_carriers=["Thomas Brown, Surveyor"],
        date_warrant_or_entry="1852-03-10",
        date_surveyed="1853-06-15",
        date_patented="1854-09-01",
        aliquot_description="NE1/4 S12 T78N R24W",
        audit=golden_audit,
        media_ids=[SAMPLE_MEDIA_UUID_1],
        associated_people=[sample_source_associated_person],
        tombstone=sample_source_tombstone,
    )

    assert rec.issuing_authority == "United States General Land Office"
    assert rec.instrument_locator == "GLO Patent Vol. 14, p. 202"
    assert rec.patentee_name_raw == "Glenn Lehman"
    assert rec.grant_basis is LandGrantBasis.BOUNTY_LAND
    assert rec.patentee_id == IndividualID("IND-000001")
    assert str(rec) == "LandGrantRecord [PATENT] Glenn Lehman (GLO Patent Vol. 14, p. 202)"

    assert LandGrantRecord.from_dict(rec.to_dict()) == rec
    assert LandGrantRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Minimal round-trip, guarded evolve(), pre-typed payloads, and Hypothesis.
# ==============================================================================


@pytest.mark.unit
def test_land_grant_minimal_evolve_and_direct_objects(
    golden_audit: AuditStamp,
) -> None:
    """Verify minimal round-trip, guarded evolve() coercion, and direct object pass-through."""
    minimal = LandGrantRecord.create(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=_URN_SRC,
        description="Pennsylvania Land Warrant.",
        repository_id=RepositoryID("REP-000001"),
        issuing_authority="Commonwealth of Pennsylvania",
        instrument_locator="Warrant 88",
        patentee_name_raw="John Lehman",
        parcel={"location_raw": "Hopewell Township, Cumberland County, PA"},
        record_type=SourceRecordType.WARRANT,
        audit=golden_audit,
        media_ids=[MediaID(SAMPLE_MEDIA_UUID_1)],
    )
    assert LandGrantRecord.from_dict(minimal.to_dict()) == minimal

    evolved = minimal.evolve(
        grant_basis="cash_entry",
        office_location_id="LOC-000001",
        date_patented="1794-05-12",
        aliquot_description="SE1/4 S4",
    )
    assert evolved is not minimal
    assert evolved.grant_basis is LandGrantBasis.CASH_ENTRY
    assert evolved.office_location_id == LocationID("LOC-000001")
    assert str(evolved.date_patented) == "1794-05-12"
    assert evolved.aliquot_description == "SE1/4 S4"

    direct_urn_rec = LandGrantRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=ArchivalURN(_URN_LAND),
        description="Direct ArchivalURN check.",
        repository_id="REP-000001",
        issuing_authority="GLO",
        instrument_locator="Pat. 1402",
        patentee_name_raw="John Lehman",
        parcel=LandParcel.create(location_raw="Polk County, IA"),
        audit=golden_audit,
    )
    direct_payload: dict[str, Any] = {
        **direct_urn_rec.to_dict(),
        "audit": golden_audit,
    }
    assert LandGrantRecord.from_dict(direct_payload) == direct_urn_rec


@pytest.mark.unit
@given(patentee=_ST_TRIMMED_TEXT)
def test_land_grant_hypothesis_roundtrip_and_whitespace_idempotence(
    patentee: str,
) -> None:
    """Verify Hypothesis-generated patentee names normalize and round-trip via JSON."""
    rec = LandGrantRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_SRC,
        description="Property-based grant record.",
        repository_id="REP-000001",
        issuing_authority="Commonwealth of Pennsylvania",
        instrument_locator="Warrant 88",
        patentee_name_raw=f"  {patentee}  ",
        parcel={"location_raw": "Cumberland County, PA"},
    )
    assert rec.patentee_name_raw == patentee
    assert LandGrantRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized URN, category, type, basis, blank strings, and serde errors.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "match_pattern"),
    [
        ({"source_urn": "URN:LAND:BAD"}, "Invalid Land URN syntax"),
        ({"record_category": SourceRecordCategory.VITAL}, "requires record_category in"),
        ({"record_type": SourceRecordType.DEATH_CERTIFICATE}, "requires record_type in"),
        ({"grant_basis": "NOT_A_BASIS"}, "Invalid LandGrantBasis"),
        ({"issuing_authority": "   "}, "issuing_authority"),
        ({"instrument_locator": "   "}, "instrument_locator"),
        ({"patentee_name_raw": "   "}, "patentee_name_raw"),
    ],
    ids=[
        "invalid-land-urn",
        "invalid-category",
        "invalid-record-type",
        "invalid-grant-basis",
        "blank-authority",
        "blank-locator",
        "blank-patentee",
    ],
)
def test_land_grant_create_validation_errors(
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify LandGrantRecord.create rejects invalid URNs, enums, and blank strings."""
    base_args: dict[str, Any] = {
        "source_id": SAMPLE_SOURCE_UUID_1,
        "source_urn": _URN_SRC,
        "description": "Validation check",
        "repository_id": "REP-000001",
        "issuing_authority": "GLO",
        "instrument_locator": "Warrant 88",
        "patentee_name_raw": "John Lehman",
        "parcel": {"location_raw": "Cumberland County, PA"},
    }
    base_args.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        LandGrantRecord.create(**base_args)


@pytest.mark.unit
@pytest.mark.regression
def test_land_grant_from_dict_error_branches(
    golden_audit: AuditStamp,
) -> None:
    """Verify LandGrantRecord.from_dict rejects non-dicts, missing keys, and bad fields."""
    minimal = LandGrantRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_SRC,
        description="Baseline payload",
        repository_id="REP-000001",
        issuing_authority="GLO",
        instrument_locator="Warrant 88",
        patentee_name_raw="John Lehman",
        parcel={"location_raw": "Cumberland County, PA"},
        audit=golden_audit,
    )
    base_dict = minimal.to_dict()

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        LandGrantRecord.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id"):
        LandGrantRecord.from_dict({"source_id": SAMPLE_SOURCE_UUID_1})

    with pytest.raises(
        ModelFormatError, match="'surveyor_or_chain_carriers' must be a list or tuple"
    ):
        LandGrantRecord.from_dict({**base_dict, "surveyor_or_chain_carriers": "bad"})

    with pytest.raises(ModelFormatError, match="audit must be an AuditStamp or dictionary"):
        LandGrantRecord.from_dict({**base_dict, "audit": "bad"})


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on LandGrantRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_land_grant_runtime_immutability(
    golden_audit: AuditStamp,
) -> None:
    """Verify LandGrantRecord rejects runtime attribute mutation on frozen instances."""
    rec = LandGrantRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_SRC,
        description="Immutability check",
        repository_id="REP-000001",
        issuing_authority="GLO",
        instrument_locator="Warrant 88",
        patentee_name_raw="John Lehman",
        parcel={"location_raw": "Cumberland County, PA"},
        audit=golden_audit,
    )
    assert_model_frozen_attr(rec, "patentee_name_raw", "Mutated Patentee")
    assert_model_frozen_attr(rec, "source_id", SourceID(SAMPLE_SOURCE_UUID_1))
