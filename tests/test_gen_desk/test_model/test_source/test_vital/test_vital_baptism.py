"""Path: tests/test_gen_desk/test_model/test_source/test_vital/test_vital_baptism.py

Atomized unit, regression, property-based, and invariant tests for BaptismRecord.

Operational Role:
    Exercises BaptismRecord creation, SourceRecord inheritance, CHURCH/VITAL
    category bounds, EventDate and Sex coercion, guarded evolve() coercion,
    Hypothesis JSON round-trip invariants, runtime frozen immutability, and
    defensive validation errors.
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
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import (
    IndividualID,
    LocationID,
    MediaID,
    OrganizationID,
    RepositoryID,
    SiteID,
    SourceID,
)
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.vital import BaptismRecord

__version__ = "1.0.1+build.1"

_ST_TRIMMED_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=40,
).filter(lambda s: s == s.strip() and len(s) > 0)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end BaptismRecord creation and round-trip smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_baptism_record_smoke_create_and_roundtrip(
    golden_audit: AuditStamp,
    sample_source_tombstone: Tombstone[SourceID],
    sample_source_associated_person: AssociatedIndividual,
) -> None:
    """Verify BaptismRecord.create with full parish register details and serialization."""
    dob = EventDate.create("1872-03-01")
    bap_date = EventDate.create("1872-06-09")

    rec = BaptismRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn="URN:SRC:1872:US_NH_CONCORD:BAP_VOL2_P18",
        description="Baptism of Grace E. Abbott at St. Paul's Episcopal Church.",
        repository_id="REP-000001",
        church_name_raw="  St. Paul's Episcopal Church  ",
        baptized_name_raw="  Grace E. Abbott  ",
        date_of_baptism=bap_date,
        record_category="church",
        record_type="baptism_register",
        church_org_id="ORG-000015",
        church_site_id="SID-000003",
        location_id="LOC-000001",
        denomination="Episcopal",
        volume_title="Parish Register Vol. II (1865-1885)",
        register_locator="Page 18, Entry 4",
        individual_id="IND-000007",
        sex="F",
        date_of_birth=dob,
        place_of_birth_raw="Concord, NH",
        officiant_name_raw="Rev. James H. Eames",
        father_name_raw="John H. Abbott",
        mother_name_raw="Mary E. Colby",
        sponsors_or_godparents=["Elizabeth Colby", "Henry A. Kimball"],
        audit=golden_audit,
        media_ids=[SAMPLE_MEDIA_UUID_1],
        associated_people=[sample_source_associated_person],
        tombstone=sample_source_tombstone,
    )

    assert rec.church_name_raw == "St. Paul's Episcopal Church"
    assert rec.baptized_name_raw == "Grace E. Abbott"
    assert rec.church_org_id == OrganizationID("ORG-000015")
    assert rec.church_site_id == SiteID("SID-000003")
    assert rec.location_id == LocationID("LOC-000001")
    assert rec.individual_id == IndividualID("IND-000007")
    assert rec.sex is Sex.FEMALE
    assert rec.sponsors_or_godparents == ["Elizabeth Colby", "Henry A. Kimball"]
    assert str(rec) == "BaptismRecord [Grace E. Abbott @ St. Paul's Episcopal Church] (1872-06-09)"

    payload = rec.to_dict()
    assert payload["church_org_id"] == "ORG-000015"
    assert payload["church_site_id"] == "SID-000003"
    assert payload["denomination"] == "Episcopal"
    assert BaptismRecord.from_dict(payload) == rec
    assert BaptismRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Minimal serialization, evolve(), pre-typed payloads, and Hypothesis.
# ==============================================================================


@pytest.mark.unit
def test_baptism_minimal_roundtrip_evolve_and_direct_objects(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify minimal BaptismRecord round-trip, evolve(), and pre-typed payloads."""
    minimal = BaptismRecord.create(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="Cradle Roll Entry.",
        repository_id=RepositoryID("REP-000001"),
        church_name_raw="First Congregational Church",
        baptized_name_raw="Arthur W. Colby",
        date_of_baptism="1873-05-11",
        record_category=SourceRecordCategory.VITAL,
        record_type=SourceRecordType.CRADLE_ROLL,
        audit=golden_audit,
        media_ids=[MediaID(SAMPLE_MEDIA_UUID_1)],
    )
    min_dict = minimal.to_dict()
    for opt_key in (
        "church_org_id",
        "church_site_id",
        "location_id",
        "denomination",
        "volume_title",
        "register_locator",
        "individual_id",
        "sex",
        "date_of_birth",
        "place_of_birth_raw",
        "officiant_name_raw",
        "father_name_raw",
        "mother_name_raw",
    ):
        assert opt_key not in min_dict
    assert BaptismRecord.from_dict(min_dict) == minimal

    evolved = minimal.evolve(
        sex="M",
        register_locator="Page 19, Entry 1",
    )
    assert evolved is not minimal
    assert evolved.sex is Sex.MALE
    assert evolved.register_locator == "Page 19, Entry 1"

    # Direct constructor trims church_name_raw and baptized_name_raw.
    direct = BaptismRecord(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="Direct trim test",
        repository_id=RepositoryID("REP-000001"),
        audit=golden_audit,
        church_name_raw="  Trimmed Church  ",
        baptized_name_raw="  Trimmed Infant  ",
        date_of_baptism=EventDate.create("1873-05-11"),
    )
    assert direct.church_name_raw == "Trimmed Church"
    assert direct.baptized_name_raw == "Trimmed Infant"

    # Direct AuditStamp and EventDate objects passed in from_dict.
    dob = EventDate.create("1873-03-01")
    direct_payload: dict[str, Any] = {
        **direct.to_dict(),
        "audit": golden_audit,
        "date_of_baptism": direct.date_of_baptism,
        "date_of_birth": dob,
    }
    restored_direct = BaptismRecord.from_dict(direct_payload)
    assert restored_direct.date_of_birth == dob


@pytest.mark.unit
@given(
    church_name=_ST_TRIMMED_TEXT,
    baptized_name=_ST_TRIMMED_TEXT,
)
def test_baptism_hypothesis_roundtrip_and_whitespace_idempotence(
    church_name: str,
    baptized_name: str,
) -> None:
    """Verify Hypothesis-generated church and baptized names normalize and round-trip via JSON."""
    rec = BaptismRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn="URN:SRC:1873:US_NH_CONCORD:BAP_VOL2_P20",
        description="Property-based baptism record.",
        repository_id="REP-000001",
        church_name_raw=f"  {church_name}  ",
        baptized_name_raw=f"  {baptized_name}  ",
        date_of_baptism="1873-05-11",
    )
    assert rec.church_name_raw == church_name
    assert rec.baptized_name_raw == baptized_name
    assert BaptismRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized category, record_type, blank string, date, and dict errors.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "match_pattern"),
    [
        ({"record_category": SourceRecordCategory.MILITARY}, "requires record_category in"),
        ({"record_type": SourceRecordType.BIRTH_CERTIFICATE}, "requires record_type in"),
        ({"church_name_raw": "   "}, "church_name_raw"),
        ({"baptized_name_raw": "   "}, "baptized_name_raw"),
        ({"date_of_baptism": 18730511}, "Invalid 'date_of_baptism' payload"),
    ],
    ids=[
        "invalid-category",
        "invalid-record-type",
        "blank-church-name",
        "blank-baptized-name",
        "int-baptism-date",
    ],
)
def test_baptism_create_validation_errors(
    canonical_source_urn: SourceURN,
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify BaptismRecord.create rejects invalid categories, record_types, strings, and dates."""
    base_args: dict[str, Any] = {
        "source_id": SAMPLE_SOURCE_UUID_1,
        "source_urn": canonical_source_urn,
        "description": "Validation check",
        "repository_id": "REP-000001",
        "church_name_raw": "First Congregational Church",
        "baptized_name_raw": "Arthur W. Colby",
        "date_of_baptism": "1873-05-11",
    }
    base_args.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        BaptismRecord.create(**base_args)


@pytest.mark.unit
@pytest.mark.regression
def test_baptism_from_dict_error_branches(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify BaptismRecord.from_dict rejects non-dicts, missing keys, and bad audits."""
    minimal = BaptismRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_source_urn,
        description="Baseline valid payload",
        repository_id="REP-000001",
        church_name_raw="First Congregational Church",
        baptized_name_raw="Arthur W. Colby",
        date_of_baptism="1873-05-11",
        audit=golden_audit,
    )
    base_dict = minimal.to_dict()

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        BaptismRecord.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id"):
        BaptismRecord.from_dict({"source_id": SAMPLE_SOURCE_UUID_1})

    with pytest.raises(ModelFormatError, match="audit must be an AuditStamp or dictionary"):
        BaptismRecord.from_dict({**base_dict, "audit": "bad"})


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on BaptismRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_baptism_runtime_immutability(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify BaptismRecord rejects runtime attribute mutation on frozen instances."""
    rec = BaptismRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_source_urn,
        description="Immutability check",
        repository_id="REP-000001",
        church_name_raw="First Congregational Church",
        baptized_name_raw="Arthur W. Colby",
        date_of_baptism="1873-05-11",
        audit=golden_audit,
    )
    assert_model_frozen_attr(rec, "baptized_name_raw", "Mutated Name")
    assert_model_frozen_attr(rec, "source_id", SourceID(SAMPLE_SOURCE_UUID_1))
