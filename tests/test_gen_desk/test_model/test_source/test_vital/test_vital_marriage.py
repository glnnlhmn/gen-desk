"""Path: tests/test_gen_desk/test_model/test_source/test_vital/test_vital_marriage.py

Atomized unit, regression, property-based, and invariant tests for MarriageRecord.

Operational Role:
    Exercises MarriageRecord creation, SourceRecord inheritance, VITAL/CHURCH
    category bounds, Age and EventDate coercion, guarded evolve() coercion,
    bool-as-int rejection, Hypothesis JSON round-trip invariants, runtime frozen
    immutability, and defensive validation errors.
"""

from __future__ import annotations

from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests.test_gen_desk.conftest import INVALID_BOOL_VALUES
from tests.test_gen_desk.test_model.conftest import (
    SAMPLE_MEDIA_UUID_1,
    SAMPLE_SOURCE_UUID_1,
    assert_model_frozen_attr,
)

from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.enums.vital import MaritalStatus, UnionDissolutionType, UnionType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base.age import Age
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.vital import MarriageRecord

__version__ = "1.0.1+build.1"

_ST_TRIMMED_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=40,
).filter(lambda s: s == s.strip() and len(s) > 0)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end MarriageRecord creation and round-trip smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_marriage_record_smoke_create_and_roundtrip(
    golden_audit: AuditStamp,
    sample_source_tombstone: Tombstone[SourceID],
    sample_source_associated_person: AssociatedIndividual,
) -> None:
    """Verify MarriageRecord.create with full spouse details, ages, and serialization."""
    issued = EventDate.create("1894-06-10")
    dom = EventDate.create("1894-06-14")

    rec = MarriageRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn="URN:VITAL:MARRIAGE:1894:US_NH_CONCORD:LIC_042",
        description="Marriage License and Return of John H. Abbott and Mary E. Colby.",
        repository_id="REP-000001",
        groom_name_raw="  John H. Abbott  ",
        bride_name_raw="  Mary E. Colby  ",
        record_category="vital",
        record_type="marriage_license",
        union_type="married",
        license_number="MC-1894-042",
        date_issued=issued,
        issuing_jurisdiction_raw="Concord City Clerk, Merrimack County, NH",
        groom_id="IND-000001",
        groom_age=Age(raw_text="27 years, 3 months", years=27, months=3, days=4),
        groom_marital_status="single",
        groom_prior_dissolution="unknown",
        groom_residence_raw="Concord, NH",
        bride_id="IND-000002",
        bride_maiden_name_raw="Colby",
        bride_age=24,
        bride_marital_status="widowed",
        bride_prior_dissolution="death",
        bride_residence_raw="Bow, NH",
        date_of_marriage=dom,
        place_of_marriage_raw="First Congregational Church, Concord, NH",
        place_of_marriage_id="LOC-000001",
        officiant_name_raw="Nathan F. Carter",
        officiant_title_raw="Clergyman",
        religious_denomination="Congregational",
        witnesses=["George W. Abbott", "Sarah J. Colby"],
        audit=golden_audit,
        media_ids=[SAMPLE_MEDIA_UUID_1],
        associated_people=[sample_source_associated_person],
        tombstone=sample_source_tombstone,
    )

    assert rec.groom_name_raw == "John H. Abbott"
    assert rec.bride_name_raw == "Mary E. Colby"
    assert rec.union_type is UnionType.MARRIED
    assert rec.groom_age == Age(raw_text="27 years, 3 months", years=27, months=3, days=4)
    assert rec.bride_age == Age(years=24)
    assert rec.groom_marital_status is MaritalStatus.SINGLE
    assert rec.bride_marital_status is MaritalStatus.WIDOWED
    assert rec.groom_prior_dissolution is UnionDissolutionType.UNKNOWN
    assert rec.bride_prior_dissolution is UnionDissolutionType.DEATH
    assert str(rec) == "MarriageRecord [John H. Abbott & Mary E. Colby]"

    payload = rec.to_dict()
    assert payload["license_number"] == "MC-1894-042"
    assert payload["bride_age"] == {"years": 24}
    assert MarriageRecord.from_dict(payload) == rec
    assert MarriageRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Minimal serialization, evolve(), pre-typed payloads, and Hypothesis.
# ==============================================================================


@pytest.mark.unit
def test_marriage_minimal_roundtrip_evolve_and_age_variants(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify minimal MarriageRecord round-trip, evolve(), and Age deserialization variants."""
    minimal = MarriageRecord.create(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="Parish Marriage Register Entry.",
        repository_id=RepositoryID("REP-000001"),
        groom_name_raw="Thomas Bean",
        bride_name_raw="Esther Kimball",
        record_category=SourceRecordCategory.CHURCH,
        record_type=SourceRecordType.MARRIAGE_REGISTER,
        audit=golden_audit,
        media_ids=[MediaID(SAMPLE_MEDIA_UUID_1)],
    )
    min_dict = minimal.to_dict()
    for opt_key in (
        "license_number",
        "date_issued",
        "issuing_jurisdiction_raw",
        "groom_id",
        "groom_age",
        "groom_marital_status",
        "groom_prior_dissolution",
        "groom_residence_raw",
        "bride_id",
        "bride_maiden_name_raw",
        "bride_age",
        "bride_marital_status",
        "bride_prior_dissolution",
        "bride_residence_raw",
        "date_of_marriage",
        "place_of_marriage_raw",
        "place_of_marriage_id",
        "officiant_name_raw",
        "officiant_title_raw",
        "religious_denomination",
    ):
        assert opt_key not in min_dict
    assert MarriageRecord.from_dict(min_dict) == minimal

    evolved = minimal.evolve(
        groom_age=28,
        license_number="MC-1894-043",
    )
    assert evolved is not minimal
    assert evolved.groom_age == Age(years=28)
    assert evolved.license_number == "MC-1894-043"

    # Direct constructor trims groom_name_raw and bride_name_raw.
    direct = MarriageRecord(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="Direct trim test",
        repository_id=RepositoryID("REP-000001"),
        audit=golden_audit,
        groom_name_raw="  Trimmed Groom  ",
        bride_name_raw="  Trimmed Bride  ",
    )
    assert direct.groom_name_raw == "Trimmed Groom"
    assert direct.bride_name_raw == "Trimmed Bride"

    issued = EventDate.create("1894-06-10")
    dom = EventDate.create("1894-06-14")
    direct_payload: dict[str, Any] = {
        **min_dict,
        "audit": golden_audit,
        "date_issued": issued,
        "date_of_marriage": dom,
        "groom_age": Age(years=27),
        "bride_age": "24y",
    }
    restored_direct = MarriageRecord.from_dict(direct_payload)
    assert restored_direct.groom_age == Age(years=27)
    assert restored_direct.bride_age == Age(raw_text="24y")
    assert restored_direct.to_dict()["bride_age"] == {"raw_text": "24y"}


@pytest.mark.unit
@given(
    groom_name=_ST_TRIMMED_TEXT,
    bride_name=_ST_TRIMMED_TEXT,
    groom_age=st.integers(min_value=14, max_value=100),
)
def test_marriage_hypothesis_roundtrip_and_whitespace_idempotence(
    groom_name: str,
    bride_name: str,
    groom_age: int,
) -> None:
    """Verify Hypothesis-generated spouse names and integer ages round-trip via JSON."""
    rec = MarriageRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn="URN:SRC:1894:US_NH_CONCORD:CHURCH_MAR_10",
        description="Property-based marriage record.",
        repository_id="REP-000001",
        groom_name_raw=f"  {groom_name}  ",
        bride_name_raw=f"  {bride_name}  ",
        groom_age=groom_age,
    )
    assert rec.groom_name_raw == groom_name
    assert rec.bride_name_raw == bride_name
    assert rec.groom_age == Age(years=groom_age)
    assert MarriageRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized bool-as-int rejection, category, type, blank name, and dict errors.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize("bad_bool", INVALID_BOOL_VALUES, ids=["true", "false"])
def test_marriage_rejects_bool_as_age(
    canonical_source_urn: SourceURN,
    bad_bool: bool,
) -> None:
    """Verify MarriageRecord.create rejects boolean values passed to groom_age."""
    with pytest.raises(ModelFormatError, match="Invalid 'groom_age' payload"):
        MarriageRecord.create(
            source_id=SAMPLE_SOURCE_UUID_1,
            source_urn=canonical_source_urn,
            description="Bool age rejection",
            repository_id="REP-000001",
            groom_name_raw="Thomas Bean",
            bride_name_raw="Esther Kimball",
            groom_age=bad_bool,
        )


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "match_pattern"),
    [
        ({"record_category": SourceRecordCategory.TAX}, "requires record_category in"),
        ({"record_type": SourceRecordType.BIRTH_CERTIFICATE}, "requires record_type in"),
        ({"groom_name_raw": "   "}, "groom_name_raw"),
        ({"bride_name_raw": "   "}, "bride_name_raw"),
        ({"date_of_marriage": 1894}, "Invalid 'date_of_marriage' payload"),
    ],
    ids=[
        "invalid-category",
        "invalid-record-type",
        "blank-groom-name",
        "blank-bride-name",
        "int-marriage-date",
    ],
)
def test_marriage_create_validation_errors(
    canonical_source_urn: SourceURN,
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify MarriageRecord.create rejects invalid categories, record_types, strings, and dates."""
    base_args: dict[str, Any] = {
        "source_id": SAMPLE_SOURCE_UUID_1,
        "source_urn": canonical_source_urn,
        "description": "Validation check",
        "repository_id": "REP-000001",
        "groom_name_raw": "Thomas Bean",
        "bride_name_raw": "Esther Kimball",
    }
    base_args.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        MarriageRecord.create(**base_args)


@pytest.mark.unit
@pytest.mark.regression
def test_marriage_from_dict_error_branches(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify MarriageRecord.from_dict rejects non-dicts, missing keys, and bad audits."""
    minimal = MarriageRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_source_urn,
        description="Baseline valid payload",
        repository_id="REP-000001",
        groom_name_raw="Thomas Bean",
        bride_name_raw="Esther Kimball",
        audit=golden_audit,
    )
    base_dict = minimal.to_dict()

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        MarriageRecord.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id"):
        MarriageRecord.from_dict({"source_id": SAMPLE_SOURCE_UUID_1})

    with pytest.raises(ModelFormatError, match="audit must be an AuditStamp or dictionary"):
        MarriageRecord.from_dict({**base_dict, "audit": "bad"})


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on MarriageRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_marriage_runtime_immutability(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify MarriageRecord rejects runtime attribute mutation on frozen instances."""
    rec = MarriageRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_source_urn,
        description="Immutability check",
        repository_id="REP-000001",
        groom_name_raw="Thomas Bean",
        bride_name_raw="Esther Kimball",
        audit=golden_audit,
    )
    assert_model_frozen_attr(rec, "groom_name_raw", "Mutated Groom")
    assert_model_frozen_attr(rec, "source_id", SourceID(SAMPLE_SOURCE_UUID_1))
