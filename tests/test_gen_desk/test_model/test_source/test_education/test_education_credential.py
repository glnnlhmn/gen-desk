"""Path: tests/test_gen_desk/test_model/test_source/test_education/test_education_credential.py

Atomized unit, regression, property-based, and invariant tests for AcademicCredentialRecord.

Operational Role:
    Exercises AcademicCredentialRecord creation, URN:DIPLOMA and URN:SRC
    resolution, EducationLevel enum parsing, guarded evolve() coercion,
    Hypothesis JSON round-trip invariants, runtime frozen immutability, and
    defensive deserialization boundaries.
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
from gen_desk.core.enums.vital import EducationLevel
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, LocationID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.education import AcademicCredentialRecord

__version__ = "1.0.1+build.1"

_URN_DIP = "URN:DIPLOMA:1878:US_NH_DARTMOUTH:AB_DIPLOMA_1878"
_URN_SRC = "URN:SRC:1874:US_NH_CONCORD:HS_COMMENCEMENT_1874"

_ST_TRIMMED_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=40,
).filter(lambda s: s == s.strip() and len(s) > 0)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end AcademicCredentialRecord creation and round-trip smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_academic_credential_record_smoke_roundtrip(
    golden_audit: AuditStamp,
    sample_source_tombstone: Tombstone[SourceID],
    sample_source_associated_person: AssociatedIndividual,
) -> None:
    """Verify AcademicCredentialRecord full metadata and dict/JSON serialization."""
    issued_dt = EventDate.create("1878-06-27")

    rec = AcademicCredentialRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_DIP,
        description="Bachelor of Arts Diploma issued by Dartmouth College to Arthur W. Abbott.",
        repository_id="REP-000001",
        institution_name_raw="  Dartmouth College  ",
        subject_name_raw="  Arthur W. Abbott  ",
        date_issued_or_published=issued_dt,
        record_category="education",
        record_type="diploma",
        education_level=" coll ",
        institution_location_id="LOC-000040",
        subject_id="IND-000020",
        degree_or_credential="Artium Baccalaureus (A.B.)",
        graduation_year=1878,
        publication_title="General Catalogue of Dartmouth College",
        page_or_plate="p. 214",
        credential_note="Signed by President Samuel Colcord Bartlett.",
        audit=golden_audit,
        media_ids=[SAMPLE_MEDIA_UUID_1],
        associated_people=[sample_source_associated_person],
        tombstone=sample_source_tombstone,
    )

    assert rec.institution_name_raw == "Dartmouth College"
    assert rec.subject_name_raw == "Arthur W. Abbott"
    assert rec.education_level is EducationLevel.COLL
    assert rec.institution_location_id == LocationID("LOC-000040")
    assert rec.subject_id == IndividualID("IND-000020")
    assert rec.graduation_year == 1878
    assert str(rec) == "AcademicCredentialRecord [DIPLOMA] Arthur W. Abbott - Dartmouth College"

    payload = rec.to_dict()
    assert payload["education_level"] == "COLL"
    assert payload["graduation_year"] == 1878
    assert AcademicCredentialRecord.from_dict(payload) == rec
    assert AcademicCredentialRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Minimal round-trip, guarded evolve(), pre-typed payloads, and Hypothesis.
# ==============================================================================


@pytest.mark.unit
def test_academic_credential_minimal_evolve_and_direct_objects(
    golden_audit: AuditStamp,
) -> None:
    """Verify minimal round-trip, guarded evolve() coercion, and direct object pass-through."""
    minimal = AcademicCredentialRecord.create(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=_URN_SRC,
        description="Concord High School Commencement Program, Class of 1874.",
        repository_id=RepositoryID("REP-000001"),
        institution_name_raw="Concord High School",
        subject_name_raw="Arthur W. Abbott",
        date_issued_or_published="1874-06-20",
        record_type=SourceRecordType.COMMENCEMENT_PROGRAM,
        audit=golden_audit,
        media_ids=[MediaID(SAMPLE_MEDIA_UUID_1)],
    )
    assert AcademicCredentialRecord.from_dict(minimal.to_dict()) == minimal

    evolved = minimal.evolve(
        education_level="hs",
        subject_id="IND-000020",
        graduation_year=1874,
    )
    assert evolved is not minimal
    assert evolved.education_level is EducationLevel.HS
    assert evolved.subject_id == IndividualID("IND-000020")
    assert evolved.graduation_year == 1874

    direct_urn_rec = AcademicCredentialRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=ArchivalURN(_URN_DIP),
        description="Direct ArchivalURN and EducationLevel instance check.",
        repository_id="REP-000001",
        institution_name_raw="Dartmouth College",
        subject_name_raw="Arthur W. Abbott",
        date_issued_or_published=EventDate.create("1878-06-27"),
        education_level=EducationLevel.GRAD,
        audit=golden_audit,
    )
    assert direct_urn_rec.source_urn == ArchivalURN(_URN_DIP)
    assert direct_urn_rec.education_level is EducationLevel.GRAD

    direct_payload: dict[str, Any] = {
        **direct_urn_rec.to_dict(),
        "audit": golden_audit,
        "date_issued_or_published": direct_urn_rec.date_issued_or_published,
    }
    assert AcademicCredentialRecord.from_dict(direct_payload) == direct_urn_rec


@pytest.mark.unit
@given(
    institution=_ST_TRIMMED_TEXT,
    subject=_ST_TRIMMED_TEXT,
)
def test_academic_credential_hypothesis_roundtrip_and_whitespace_idempotence(
    institution: str,
    subject: str,
) -> None:
    """Verify Hypothesis-generated institution and subject names round-trip via JSON."""
    rec = AcademicCredentialRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_SRC,
        description="Property-based credential check.",
        repository_id="REP-000001",
        institution_name_raw=f"  {institution}  ",
        subject_name_raw=f"  {subject}  ",
        date_issued_or_published="1874-06-20",
    )
    assert rec.institution_name_raw == institution
    assert rec.subject_name_raw == subject
    assert AcademicCredentialRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized URN, category, type, blank string, date, and dict errors.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "match_pattern"),
    [
        ({"source_urn": "URN:DIPLOMA:BAD"}, "Invalid Diploma URN syntax"),
        ({"record_category": SourceRecordCategory.VITAL}, "requires record_category in"),
        ({"record_type": SourceRecordType.DEATH_CERTIFICATE}, "requires record_type in"),
        ({"education_level": "NOT_A_LEVEL"}, "Invalid EducationLevel"),
        ({"institution_name_raw": "   "}, "institution_name_raw"),
        ({"subject_name_raw": "   "}, "subject_name_raw"),
        ({"date_issued_or_published": 18780627}, "Invalid 'date_issued_or_published' payload"),
    ],
    ids=[
        "invalid-diploma-urn",
        "invalid-category",
        "invalid-record-type",
        "invalid-education-level",
        "blank-institution",
        "blank-subject",
        "int-issued-date",
    ],
)
def test_academic_credential_create_validation_errors(
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify AcademicCredentialRecord.create rejects invalid URNs, enums, strings, and dates."""
    base_args: dict[str, Any] = {
        "source_id": SAMPLE_SOURCE_UUID_1,
        "source_urn": _URN_SRC,
        "description": "Validation check",
        "repository_id": "REP-000001",
        "institution_name_raw": "Concord High School",
        "subject_name_raw": "Arthur W. Abbott",
        "date_issued_or_published": "1874-06-20",
    }
    base_args.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        AcademicCredentialRecord.create(**base_args)


@pytest.mark.unit
@pytest.mark.regression
def test_academic_credential_from_dict_error_branches(
    golden_audit: AuditStamp,
) -> None:
    """Verify AcademicCredentialRecord.from_dict rejects non-dicts, missing keys, and bad audits."""
    minimal = AcademicCredentialRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_SRC,
        description="Baseline payload",
        repository_id="REP-000001",
        institution_name_raw="Concord High School",
        subject_name_raw="Arthur W. Abbott",
        date_issued_or_published="1874-06-20",
        audit=golden_audit,
    )
    base_dict = minimal.to_dict()

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        AcademicCredentialRecord.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id"):
        AcademicCredentialRecord.from_dict({"source_id": SAMPLE_SOURCE_UUID_1})

    with pytest.raises(ModelFormatError, match="audit must be an AuditStamp or dictionary"):
        AcademicCredentialRecord.from_dict({**base_dict, "audit": "bad"})


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on AcademicCredentialRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_academic_credential_runtime_immutability(
    golden_audit: AuditStamp,
) -> None:
    """Verify AcademicCredentialRecord rejects runtime attribute mutation on frozen instances."""
    rec = AcademicCredentialRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_SRC,
        description="Immutability check",
        repository_id="REP-000001",
        institution_name_raw="Concord High School",
        subject_name_raw="Arthur W. Abbott",
        date_issued_or_published="1874-06-20",
        audit=golden_audit,
    )
    assert_model_frozen_attr(rec, "institution_name_raw", "Mutated School")
    assert_model_frozen_attr(rec, "source_id", SourceID(SAMPLE_SOURCE_UUID_1))
