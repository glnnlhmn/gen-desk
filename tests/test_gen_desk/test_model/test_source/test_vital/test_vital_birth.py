"""Path: tests/test_gen_desk/test_model/test_source/test_vital/test_vital_birth.py

Atomized unit, regression, property-based, and invariant tests for BirthRecord.

Operational Role:
    Exercises BirthRecord creation, SourceRecord inheritance, VITAL category
    bounds, EventDate and Sex coercion, guarded evolve() coercion, Hypothesis
    JSON round-trip invariants, runtime frozen immutability, and defensive
    validation errors.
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

from gen_desk.core.enums.core import Sex
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.enums.vital import BirthPlurality, VitalModifier
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, LocationID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import SourceURN, VitalCertificateUrn
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.vital import BirthRecord

__version__ = "1.0.1+build.1"

_ST_TRIMMED_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=40,
).filter(lambda s: s == s.strip() and len(s) > 0)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end BirthRecord creation and round-trip smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_birth_record_smoke_create_and_roundtrip(
    golden_audit: AuditStamp,
    canonical_vital_birth_urn: VitalCertificateUrn,
    sample_source_tombstone: Tombstone[SourceID],
    sample_source_associated_person: AssociatedIndividual,
) -> None:
    """Verify BirthRecord.create with full metadata, properties, and dict/JSON serialization."""
    dob = EventDate.create("1895-04-12")
    filed = EventDate.create("1895-04-15")

    rec = BirthRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_vital_birth_urn,
        description="Civil Birth Certificate of Samuel H. Abbott, Concord, NH.",
        repository_id="REP-000001",
        child_name_raw="  Samuel H. Abbott  ",
        date_of_birth=dob,
        place_of_birth_raw="  Concord, Merrimack County, NH  ",
        record_type="birth_certificate",
        child_id="IND-000001",
        sex="M",
        plurality="twin",
        birth_order="1st of Twins (2nd child)",
        is_stillborn=False,
        vital_modifier="posthumous",
        time_of_birth="04:30 AM",
        place_of_birth_id="LOC-000001",
        legitimacy=True,
        certificate_number="NH-1895-0104",
        registration_district="Concord Ward 4",
        date_filed=filed,
        father_name_raw="John H. Abbott",
        mother_maiden_name_raw="Mary E. Colby",
        audit=golden_audit,
        media_ids=[SAMPLE_MEDIA_UUID_1],
        associated_people=[sample_source_associated_person],
        tombstone=sample_source_tombstone,
    )

    assert rec.source_id == SourceID(SAMPLE_SOURCE_UUID_1)
    assert rec.record_category is SourceRecordCategory.VITAL
    assert rec.record_type is SourceRecordType.BIRTH_CERTIFICATE
    assert rec.child_name_raw == "Samuel H. Abbott"
    assert rec.place_of_birth_raw == "Concord, Merrimack County, NH"
    assert rec.child_id == IndividualID("IND-000001")
    assert rec.sex is Sex.MALE
    assert rec.plurality is BirthPlurality.TWIN
    assert rec.vital_modifier is VitalModifier.POSTHUMOUS
    assert rec.place_of_birth_id == LocationID("LOC-000001")
    assert rec.date_filed == filed
    assert str(rec) == "BirthRecord [Samuel H. Abbott] (1895-04-12)"

    payload = rec.to_dict()
    assert payload["child_id"] == "IND-000001"
    assert payload["vital_modifier"] == "POSTHUMOUS"
    assert BirthRecord.from_dict(payload) == rec
    assert BirthRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Minimal serialization, evolve(), pre-typed payloads, and Hypothesis.
# ==============================================================================


@pytest.mark.unit
def test_birth_minimal_roundtrip_evolve_and_direct_objects(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify minimal BirthRecord round-trip, evolve(), and pre-typed payloads."""
    minimal = BirthRecord.create(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="Town Birth Register Entry for Hannah Colby.",
        repository_id=RepositoryID("REP-000001"),
        child_name_raw="Hannah Colby",
        date_of_birth="1896-08-03",
        place_of_birth_raw="Bow, NH",
        audit=golden_audit,
        media_ids=[MediaID(SAMPLE_MEDIA_UUID_1)],
    )
    min_dict = minimal.to_dict()
    for opt_key in (
        "child_id",
        "birth_order",
        "vital_modifier",
        "time_of_birth",
        "place_of_birth_id",
        "legitimacy",
        "certificate_number",
        "registration_district",
        "date_filed",
        "father_name_raw",
        "mother_maiden_name_raw",
    ):
        assert opt_key not in min_dict
    assert BirthRecord.from_dict(min_dict) == minimal

    evolved = minimal.evolve(
        plurality="triplet",
        certificate_number="NH-1895-0105",
    )
    assert evolved is not minimal
    assert evolved.plurality is BirthPlurality.TRIPLET
    assert evolved.certificate_number == "NH-1895-0105"

    # Direct constructor trims child_name_raw and place_of_birth_raw.
    direct = BirthRecord(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="Direct init test",
        repository_id=RepositoryID("REP-000001"),
        audit=golden_audit,
        child_name_raw="  Trimmed Child  ",
        date_of_birth=EventDate.create("1896-08-03"),
        place_of_birth_raw="  Trimmed Place  ",
    )
    assert direct.child_name_raw == "Trimmed Child"
    assert direct.place_of_birth_raw == "Trimmed Place"

    filed = EventDate.create("1896-08-10")
    direct_payload: dict[str, Any] = {
        **direct.to_dict(),
        "audit": golden_audit,
        "date_of_birth": direct.date_of_birth,
        "date_filed": filed,
    }
    restored_direct = BirthRecord.from_dict(direct_payload)
    assert restored_direct.date_filed == filed


@pytest.mark.unit
@given(
    child_name=_ST_TRIMMED_TEXT,
    place_raw=_ST_TRIMMED_TEXT,
)
def test_birth_hypothesis_roundtrip_and_whitespace_idempotence(
    child_name: str,
    place_raw: str,
) -> None:
    """Verify Hypothesis-generated child and birthplace names normalize and round-trip via JSON."""
    rec = BirthRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn="URN:SRC:1896:US_NH_CONCORD:BIRTH_REG_13",
        description="Property-based birth record.",
        repository_id="REP-000001",
        child_name_raw=f"  {child_name}  ",
        date_of_birth="1896-08-03",
        place_of_birth_raw=f"  {place_raw}  ",
    )
    assert rec.child_name_raw == child_name
    assert rec.place_of_birth_raw == place_raw
    assert BirthRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized category, record_type, blank string, date, and dict errors.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "match_pattern"),
    [
        ({"record_type": SourceRecordType.DEATH_CERTIFICATE}, "requires record_type in"),
        ({"child_name_raw": "   "}, "child_name_raw"),
        ({"place_of_birth_raw": "   "}, "place_of_birth_raw"),
        ({"date_of_birth": 18960803}, "Invalid 'date_of_birth' payload"),
    ],
    ids=[
        "invalid-record-type",
        "blank-child-name",
        "blank-birth-place",
        "int-birth-date",
    ],
)
def test_birth_create_validation_errors(
    canonical_source_urn: SourceURN,
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify BirthRecord.create rejects invalid record_types, strings, and dates."""
    base_args: dict[str, Any] = {
        "source_id": SAMPLE_SOURCE_UUID_1,
        "source_urn": canonical_source_urn,
        "description": "Validation check",
        "repository_id": "REP-000001",
        "child_name_raw": "Hannah Colby",
        "date_of_birth": "1896-08-03",
        "place_of_birth_raw": "Bow, NH",
    }
    base_args.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        BirthRecord.create(**base_args)


@pytest.mark.unit
@pytest.mark.regression
def test_birth_direct_category_and_from_dict_errors(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify BirthRecord rejects wrong category and malformed dict payloads."""
    with pytest.raises(ModelFormatError, match="requires record_category VITAL"):
        BirthRecord(
            source_id=SourceID(SAMPLE_SOURCE_UUID_1),
            source_urn=canonical_source_urn,
            record_category=SourceRecordCategory.CHURCH,
            description="Wrong category",
            repository_id=RepositoryID("REP-000001"),
            audit=golden_audit,
            child_name_raw="Hannah Colby",
            date_of_birth=EventDate.create("1896-08-03"),
            place_of_birth_raw="Bow, NH",
        )

    minimal = BirthRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_source_urn,
        description="Baseline valid payload",
        repository_id="REP-000001",
        child_name_raw="Hannah Colby",
        date_of_birth="1896-08-03",
        place_of_birth_raw="Bow, NH",
        audit=golden_audit,
    )
    base_dict = minimal.to_dict()

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        BirthRecord.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id"):
        BirthRecord.from_dict({"source_id": SAMPLE_SOURCE_UUID_1})

    with pytest.raises(ModelFormatError, match="requires record_category VITAL"):
        BirthRecord.from_dict({**base_dict, "record_category": "CHURCH"})

    with pytest.raises(ModelFormatError, match="audit must be an AuditStamp or dictionary"):
        BirthRecord.from_dict({**base_dict, "audit": 123})


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on BirthRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_birth_runtime_immutability(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify BirthRecord rejects runtime attribute mutation on frozen instances."""
    rec = BirthRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_source_urn,
        description="Immutability check",
        repository_id="REP-000001",
        child_name_raw="Hannah Colby",
        date_of_birth="1896-08-03",
        place_of_birth_raw="Bow, NH",
        audit=golden_audit,
    )
    assert_model_frozen_attr(rec, "child_name_raw", "Mutated Child")
    assert_model_frozen_attr(rec, "source_id", SourceID(SAMPLE_SOURCE_UUID_1))
