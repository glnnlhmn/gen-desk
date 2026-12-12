"""Path: tests/test_gen_desk/test_model/test_source/test_vital/test_vital_divorce.py

Atomized unit, regression, property-based, and invariant tests for DivorceRecord.

Operational Role:
    Exercises DivorceRecord creation, SourceRecord inheritance, LEGAL/VITAL
    category bounds, DivorceDecreeType and LegalPlaintiff parsing, guarded
    evolve() coercion, Hypothesis JSON round-trip invariants, runtime frozen
    immutability, and defensive validation errors.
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

from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.enums.vital import DivorceDecreeType, LegalPlaintiff
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, LocationID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.vital import DivorceRecord

__version__ = "1.0.1+build.1"

_ST_TRIMMED_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=40,
).filter(lambda s: s == s.strip() and len(s) > 0)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end DivorceRecord creation and round-trip smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_divorce_record_smoke_create_and_roundtrip(
    golden_audit: AuditStamp,
    sample_source_tombstone: Tombstone[SourceID],
    sample_source_associated_person: AssociatedIndividual,
) -> None:
    """Verify DivorceRecord.create with full decree details and serialization."""
    dom = EventDate.create("1912-09-18")
    sep = EventDate.create("1919-05-01")
    granted = EventDate.create("1921-10-12")

    rec = DivorceRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn="URN:SRC:1921:US_NH_MERRIMACK:DIVORCE_114",
        description="Divorce Decree of Charles E. Marston and Clara B. Marston.",
        repository_id="REP-000001",
        court_name="  Superior Court, Merrimack County  ",
        husband_name_raw="  Charles E. Marston  ",
        wife_name_raw="  Clara B. Marston  ",
        date_decree_granted=granted,
        record_category="legal",
        record_type="divorce_decree",
        docket_number="EQ-1921-114",
        state_file_number="NH-DIV-1921-0114",
        jurisdiction_raw="Merrimack County, NH",
        jurisdiction_id="LOC-000002",
        husband_id="IND-000010",
        wife_id="IND-000011",
        wife_maiden_name_raw="Flanders",
        date_of_marriage=dom,
        place_of_marriage_raw="Concord, NH",
        date_of_separation=sep,
        plaintiff="wife",
        decree_type="ABSOLUTE",
        legal_grounds="Abandonment and refusal to cohabit",
        minor_children_count=2,
        alimony_awarded=True,
        audit=golden_audit,
        media_ids=[SAMPLE_MEDIA_UUID_1],
        associated_people=[sample_source_associated_person],
        tombstone=sample_source_tombstone,
    )

    assert rec.court_name == "Superior Court, Merrimack County"
    assert rec.husband_name_raw == "Charles E. Marston"
    assert rec.wife_name_raw == "Clara B. Marston"
    assert rec.jurisdiction_id == LocationID("LOC-000002")
    assert rec.husband_id == IndividualID("IND-000010")
    assert rec.wife_id == IndividualID("IND-000011")
    assert rec.plaintiff is LegalPlaintiff.WIFE
    assert rec.decree_type is DivorceDecreeType.ABSOLUTE
    assert rec.minor_children_count == 2
    assert rec.alimony_awarded is True
    assert str(rec) == "DivorceRecord [Charles E. Marston v. Clara B. Marston] (1921-10-12)"

    payload = rec.to_dict()
    assert payload["docket_number"] == "EQ-1921-114"
    assert payload["decree_type"] == "ABSOLUTE"
    assert DivorceRecord.from_dict(payload) == rec
    assert DivorceRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Minimal serialization, evolve(), pre-typed payloads, and Hypothesis.
# ==============================================================================


@pytest.mark.unit
def test_divorce_minimal_roundtrip_evolve_and_direct_objects(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify minimal DivorceRecord round-trip, evolve(), and pre-typed payloads."""
    minimal = DivorceRecord.create(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="Vital Divorce Report.",
        repository_id=RepositoryID("REP-000001"),
        court_name="Merrimack County Superior Court",
        husband_name_raw="George A. Colby",
        wife_name_raw="Alice M. Colby",
        date_decree_granted="1922-04-05",
        record_category=SourceRecordCategory.VITAL,
        audit=golden_audit,
        media_ids=[MediaID(SAMPLE_MEDIA_UUID_1)],
    )
    min_dict = minimal.to_dict()
    for opt_key in (
        "docket_number",
        "state_file_number",
        "jurisdiction_raw",
        "jurisdiction_id",
        "husband_id",
        "wife_id",
        "wife_maiden_name_raw",
        "date_of_marriage",
        "place_of_marriage_raw",
        "date_of_separation",
        "plaintiff",
        "legal_grounds",
        "minor_children_count",
        "alimony_awarded",
    ):
        assert opt_key not in min_dict
    assert DivorceRecord.from_dict(min_dict) == minimal

    evolved = minimal.evolve(
        plaintiff="husband",
        docket_number="EQ-1921-115",
    )
    assert evolved is not minimal
    assert evolved.plaintiff is LegalPlaintiff.HUSBAND
    assert evolved.docket_number == "EQ-1921-115"

    # Direct constructor trims court_name, husband_name_raw, and wife_name_raw.
    direct = DivorceRecord(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="Direct trim test",
        repository_id=RepositoryID("REP-000001"),
        audit=golden_audit,
        court_name="  Trimmed Court  ",
        husband_name_raw="  Trimmed Husband  ",
        wife_name_raw="  Trimmed Wife  ",
        date_decree_granted=EventDate.create("1922-04-05"),
    )
    assert direct.court_name == "Trimmed Court"
    assert direct.husband_name_raw == "Trimmed Husband"
    assert direct.wife_name_raw == "Trimmed Wife"

    dom = EventDate.create("1912-09-18")
    sep = EventDate.create("1919-05-01")
    direct_payload: dict[str, Any] = {
        **direct.to_dict(),
        "audit": golden_audit,
        "date_decree_granted": direct.date_decree_granted,
        "date_of_marriage": dom,
        "date_of_separation": sep,
    }
    restored_direct = DivorceRecord.from_dict(direct_payload)
    assert restored_direct.date_of_marriage == dom
    assert restored_direct.date_of_separation == sep


@pytest.mark.unit
@given(
    court_name=_ST_TRIMMED_TEXT,
    husband_name=_ST_TRIMMED_TEXT,
    wife_name=_ST_TRIMMED_TEXT,
)
def test_divorce_hypothesis_roundtrip_and_whitespace_idempotence(
    court_name: str,
    husband_name: str,
    wife_name: str,
) -> None:
    """Verify Hypothesis-generated court and party names normalize and round-trip via JSON."""
    rec = DivorceRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn="URN:SRC:1922:US_NH_MERRIMACK:DIVORCE_116",
        description="Property-based divorce record.",
        repository_id="REP-000001",
        court_name=f"  {court_name}  ",
        husband_name_raw=f"  {husband_name}  ",
        wife_name_raw=f"  {wife_name}  ",
        date_decree_granted="1922-04-05",
    )
    assert rec.court_name == court_name
    assert rec.husband_name_raw == husband_name
    assert rec.wife_name_raw == wife_name
    assert DivorceRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized category, record_type, decree_type, blank string, and dict errors.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "match_pattern"),
    [
        ({"record_category": SourceRecordCategory.CHURCH}, "requires record_category in"),
        ({"record_type": SourceRecordType.MARRIAGE_LICENSE}, "requires record_type in"),
        ({"decree_type": "NOT_A_DECREE"}, "Invalid DivorceDecreeType value"),
        ({"court_name": "   "}, "court_name"),
        ({"husband_name_raw": "   "}, "husband_name_raw"),
        ({"wife_name_raw": "   "}, "wife_name_raw"),
        ({"date_decree_granted": 19220405}, "Invalid 'date_decree_granted' payload"),
    ],
    ids=[
        "invalid-category",
        "invalid-record-type",
        "invalid-decree-type",
        "blank-court-name",
        "blank-husband-name",
        "blank-wife-name",
        "int-decree-date",
    ],
)
def test_divorce_create_validation_errors(
    canonical_source_urn: SourceURN,
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify DivorceRecord.create rejects invalid categories, decree types, strings, and dates."""
    base_args: dict[str, Any] = {
        "source_id": SAMPLE_SOURCE_UUID_1,
        "source_urn": canonical_source_urn,
        "description": "Validation check",
        "repository_id": "REP-000001",
        "court_name": "Court",
        "husband_name_raw": "Husband",
        "wife_name_raw": "Wife",
        "date_decree_granted": "1922-04-05",
    }
    base_args.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        DivorceRecord.create(**base_args)


@pytest.mark.unit
@pytest.mark.regression
def test_divorce_from_dict_error_branches(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify DivorceRecord.from_dict rejects non-dicts, missing keys, and bad audits."""
    minimal = DivorceRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_source_urn,
        description="Baseline valid payload",
        repository_id="REP-000001",
        court_name="Merrimack County Superior Court",
        husband_name_raw="George A. Colby",
        wife_name_raw="Alice M. Colby",
        date_decree_granted="1922-04-05",
        audit=golden_audit,
    )
    base_dict = minimal.to_dict()

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        DivorceRecord.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id"):
        DivorceRecord.from_dict({"source_id": SAMPLE_SOURCE_UUID_1})

    with pytest.raises(ModelFormatError, match="audit must be an AuditStamp or dictionary"):
        DivorceRecord.from_dict({**base_dict, "audit": "bad"})


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on DivorceRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_divorce_runtime_immutability(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify DivorceRecord rejects runtime attribute mutation on frozen instances."""
    rec = DivorceRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_source_urn,
        description="Immutability check",
        repository_id="REP-000001",
        court_name="Merrimack County Superior Court",
        husband_name_raw="George A. Colby",
        wife_name_raw="Alice M. Colby",
        date_decree_granted="1922-04-05",
        audit=golden_audit,
    )
    assert_model_frozen_attr(rec, "court_name", "Mutated Court")
    assert_model_frozen_attr(rec, "source_id", SourceID(SAMPLE_SOURCE_UUID_1))
