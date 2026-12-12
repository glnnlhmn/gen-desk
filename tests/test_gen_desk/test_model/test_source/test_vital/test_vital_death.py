"""Path: tests/test_gen_desk/test_model/test_source/test_vital/test_vital_death.py

Atomized unit, regression, property-based, and invariant tests for DeathRecord.

Operational Role:
    Exercises DeathRecord creation, SourceRecord inheritance, VITAL category
    bounds, medical/disposition fields, Age and EventDate coercion, guarded
    evolve() coercion, bool-as-int rejection, Hypothesis JSON round-trip
    invariants, runtime frozen immutability, and defensive validation errors.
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

from gen_desk.core.enums.core import Sex
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.enums.vital import DispositionType, MannerOfDeath, MaritalStatus
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, MediaID, RepositoryID, SiteID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base.age import Age
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.vital import DeathRecord

__version__ = "1.0.1+build.1"

_ST_TRIMMED_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=40,
).filter(lambda s: s == s.strip() and len(s) > 0)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end DeathRecord creation and round-trip smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_death_record_smoke_create_and_roundtrip(
    golden_audit: AuditStamp,
    sample_source_tombstone: Tombstone[SourceID],
    sample_source_associated_person: AssociatedIndividual,
) -> None:
    """Verify DeathRecord.create with full medical/disposition fields and serialization."""
    dob = EventDate.create("1867-02-10")
    dod = EventDate.create("1942-11-19")
    disp_date = EventDate.create("1942-11-22")
    filed = EventDate.create("1942-11-20")

    rec = DeathRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn="URN:VITAL:DEATH:1942:US_NH_CONCORD:CERT_819",
        description="Death Certificate of John H. Abbott, Concord, NH.",
        repository_id="REP-000001",
        decedent_name_raw="  John H. Abbott  ",
        date_of_death=dod,
        place_of_death_raw="  Margaret Pillsbury General Hospital, Concord, NH  ",
        record_type="death_certificate",
        decedent_id="IND-000001",
        sex="M",
        is_stillborn=False,
        marital_status="married",
        spouse_name_raw="Mary E. Colby",
        date_of_birth=dob,
        age_at_death=Age(raw_text="75 years, 9 months, 9 days", years=75, months=9, days=9),
        time_of_death="11:15 PM",
        place_of_death_id="LOC-000001",
        residence_raw="42 Main St., Concord, NH",
        occupation_raw="Master Carpenter",
        father_name_raw="George W. Abbott",
        mother_maiden_name_raw="Hannah Kimball",
        manner_of_death="natural",
        cause_of_death_raw="Chronic Myocarditis; Arteriosclerosis",
        attending_physician_raw="Dr. Charles R. Walker",
        informant_name_raw="Samuel H. Abbott",
        disposition_type="burial",
        disposition_date=disp_date,
        disposition_place_raw="Blossom Hill Cemetery, Concord, NH",
        disposition_site_id="SID-000001",
        undertaker_raw="Waters Funeral Home",
        certificate_number="NH-1942-0819",
        date_filed=filed,
        audit=golden_audit,
        media_ids=[SAMPLE_MEDIA_UUID_1],
        associated_people=[sample_source_associated_person],
        tombstone=sample_source_tombstone,
    )

    assert rec.decedent_name_raw == "John H. Abbott"
    assert rec.place_of_death_raw == "Margaret Pillsbury General Hospital, Concord, NH"
    assert rec.decedent_id == IndividualID("IND-000001")
    assert rec.sex is Sex.MALE
    assert rec.marital_status is MaritalStatus.MARRIED
    assert rec.manner_of_death is MannerOfDeath.NATURAL
    assert rec.disposition_type is DispositionType.BURIAL
    assert rec.disposition_site_id == SiteID("SID-000001")
    assert str(rec) == "DeathRecord [John H. Abbott] (1942-11-19)"

    payload = rec.to_dict()
    assert payload["decedent_id"] == "IND-000001"
    assert payload["disposition_site_id"] == "SID-000001"
    assert DeathRecord.from_dict(payload) == rec
    assert DeathRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Age variants, minimal round-trip, evolve(), and Hypothesis properties.
# ==============================================================================


@pytest.mark.unit
def test_death_minimal_roundtrip_evolve_and_age_variants(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify minimal DeathRecord round-trip, evolve(), and Age deserialization variants."""
    minimal = DeathRecord.create(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="Town Death Register Entry.",
        repository_id=RepositoryID("REP-000001"),
        decedent_name_raw="Mary E. Abbott",
        date_of_death="1943-01-12",
        place_of_death_raw="Concord, NH",
        audit=golden_audit,
        media_ids=[MediaID(SAMPLE_MEDIA_UUID_1)],
    )
    min_dict = minimal.to_dict()
    for opt_key in (
        "decedent_id",
        "marital_status",
        "spouse_name_raw",
        "date_of_birth",
        "age_at_death",
        "time_of_death",
        "place_of_death_id",
        "residence_raw",
        "occupation_raw",
        "father_name_raw",
        "mother_maiden_name_raw",
        "manner_of_death",
        "cause_of_death_raw",
        "attending_physician_raw",
        "informant_name_raw",
        "disposition_type",
        "disposition_date",
        "disposition_place_raw",
        "disposition_site_id",
        "undertaker_raw",
        "certificate_number",
        "date_filed",
    ):
        assert opt_key not in min_dict
    assert DeathRecord.from_dict(min_dict) == minimal

    evolved = minimal.evolve(
        age_at_death=76,
        certificate_number="NH-1942-0820",
    )
    assert evolved is not minimal
    assert evolved.age_at_death == Age(years=76)
    assert evolved.certificate_number == "NH-1942-0820"

    # Direct constructor trims decedent_name_raw and place_of_death_raw.
    direct = DeathRecord(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="Direct trim test",
        repository_id=RepositoryID("REP-000001"),
        audit=golden_audit,
        decedent_name_raw="  Trimmed Decedent  ",
        date_of_death=EventDate.create("1943-01-12"),
        place_of_death_raw="  Trimmed Place  ",
    )
    assert direct.decedent_name_raw == "Trimmed Decedent"
    assert direct.place_of_death_raw == "Trimmed Place"

    # Direct AuditStamp, EventDate, Age, int age, and string age in from_dict.
    direct_payload: dict[str, Any] = {
        **min_dict,
        "audit": golden_audit,
        "date_of_death": minimal.date_of_death,
        "age_at_death": Age(years=75),
    }
    restored_direct = DeathRecord.from_dict(direct_payload)
    assert restored_direct.age_at_death == Age(years=75)
    assert restored_direct.to_dict()["age_at_death"] == {"years": 75}

    assert DeathRecord.from_dict({**min_dict, "age_at_death": 75}).age_at_death == Age(years=75)
    restored_str_age = DeathRecord.from_dict({**min_dict, "age_at_death": "75y"})
    assert restored_str_age.age_at_death == Age(raw_text="75y")
    assert restored_str_age.to_dict()["age_at_death"] == {"raw_text": "75y"}


@pytest.mark.unit
@given(
    decedent_name=_ST_TRIMMED_TEXT,
    place_raw=_ST_TRIMMED_TEXT,
    age_years=st.integers(min_value=0, max_value=120),
)
def test_death_hypothesis_roundtrip_and_whitespace_idempotence(
    decedent_name: str,
    place_raw: str,
    age_years: int,
) -> None:
    """Verify Hypothesis-generated decedent names and integer ages round-trip via JSON."""
    rec = DeathRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn="URN:SRC:1943:US_NH_CONCORD:DEATH_REG_23",
        description="Property-based death record.",
        repository_id="REP-000001",
        decedent_name_raw=f"  {decedent_name}  ",
        date_of_death="1943-01-12",
        place_of_death_raw=f"  {place_raw}  ",
        age_at_death=age_years,
    )
    assert rec.decedent_name_raw == decedent_name
    assert rec.place_of_death_raw == place_raw
    assert rec.age_at_death == Age(years=age_years)
    assert DeathRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized bool-as-int rejection, record_type, string, and dict errors.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize("bad_bool", INVALID_BOOL_VALUES, ids=["true", "false"])
def test_death_rejects_bool_as_age(
    canonical_source_urn: SourceURN,
    bad_bool: bool,
) -> None:
    """Verify DeathRecord.create rejects boolean values passed to age_at_death."""
    with pytest.raises(ModelFormatError, match="Invalid 'age_at_death' payload"):
        DeathRecord.create(
            source_id=SAMPLE_SOURCE_UUID_1,
            source_urn=canonical_source_urn,
            description="Bool age rejection",
            repository_id="REP-000001",
            decedent_name_raw="Mary E. Abbott",
            date_of_death="1943-01-12",
            place_of_death_raw="Concord, NH",
            age_at_death=bad_bool,
        )


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "match_pattern"),
    [
        ({"record_type": SourceRecordType.BIRTH_CERTIFICATE}, "requires record_type in"),
        ({"decedent_name_raw": "   "}, "decedent_name_raw"),
        ({"place_of_death_raw": "   "}, "place_of_death_raw"),
        ({"date_of_death": 19430112}, "Invalid 'date_of_death' payload"),
    ],
    ids=[
        "invalid-record-type",
        "blank-decedent-name",
        "blank-death-place",
        "int-death-date",
    ],
)
def test_death_create_validation_errors(
    canonical_source_urn: SourceURN,
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify DeathRecord.create rejects invalid record_types, strings, and dates."""
    base_args: dict[str, Any] = {
        "source_id": SAMPLE_SOURCE_UUID_1,
        "source_urn": canonical_source_urn,
        "description": "Validation check",
        "repository_id": "REP-000001",
        "decedent_name_raw": "Mary E. Abbott",
        "date_of_death": "1943-01-12",
        "place_of_death_raw": "Concord, NH",
    }
    base_args.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        DeathRecord.create(**base_args)


@pytest.mark.unit
@pytest.mark.regression
def test_death_direct_category_and_from_dict_errors(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify DeathRecord rejects wrong category and malformed dict payloads."""
    with pytest.raises(ModelFormatError, match="requires record_category VITAL"):
        DeathRecord(
            source_id=SourceID(SAMPLE_SOURCE_UUID_1),
            source_urn=canonical_source_urn,
            record_category=SourceRecordCategory.CHURCH,
            description="Wrong category",
            repository_id=RepositoryID("REP-000001"),
            audit=golden_audit,
            decedent_name_raw="Mary E. Abbott",
            date_of_death=EventDate.create("1943-01-12"),
            place_of_death_raw="Concord, NH",
        )

    minimal = DeathRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_source_urn,
        description="Baseline valid payload",
        repository_id="REP-000001",
        decedent_name_raw="Mary E. Abbott",
        date_of_death="1943-01-12",
        place_of_death_raw="Concord, NH",
        audit=golden_audit,
    )
    base_dict = minimal.to_dict()

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        DeathRecord.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id"):
        DeathRecord.from_dict({"source_id": SAMPLE_SOURCE_UUID_1})

    with pytest.raises(ModelFormatError, match="requires record_category VITAL"):
        DeathRecord.from_dict({**base_dict, "record_category": "LEGAL"})

    with pytest.raises(ModelFormatError, match="audit must be an AuditStamp or dictionary"):
        DeathRecord.from_dict({**base_dict, "audit": 999})


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on DeathRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_death_runtime_immutability(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify DeathRecord rejects runtime attribute mutation on frozen instances."""
    rec = DeathRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_source_urn,
        description="Immutability check",
        repository_id="REP-000001",
        decedent_name_raw="Mary E. Abbott",
        date_of_death="1943-01-12",
        place_of_death_raw="Concord, NH",
        audit=golden_audit,
    )
    assert_model_frozen_attr(rec, "decedent_name_raw", "Mutated Decedent")
    assert_model_frozen_attr(rec, "source_id", SourceID(SAMPLE_SOURCE_UUID_1))
