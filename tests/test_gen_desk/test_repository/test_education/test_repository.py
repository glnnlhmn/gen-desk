"""Path: tests/test_gen_desk/test_repository/test_education/test_repository.py

Unit, integration, and regression tests for AcademicCredentialRepository.

Operational Role:
    1:1 verification suite for src/gda/repository/education/repository.py.
    Validates CRUD and specialized analytical queries for
    AcademicCredentialRecord sources.
"""

from __future__ import annotations

import pytest

import gen_desk.repository.education.repository as edu_repo_mod
from gen_desk.core.enums.sources import SourceRecordType
from gen_desk.core.enums.vital import EducationLevel
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.id import IndividualID, LocationID, RepositoryID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.source.education.credential import AcademicCredentialRecord
from gen_desk.repository.education.repository import AcademicCredentialRepository
from gen_desk.repository.errors import RecordNotFoundError

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest and table name wiring smoke checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_education_repository_dunder_all_and_table_name(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify gda.repository.education.repository.__all__ and table name binding."""
    assert edu_repo_mod.__all__ == sorted(edu_repo_mod.__all__)
    assert (
        AcademicCredentialRepository(session_manager=seeded_session).table_name
        == "education_credentials"
    )


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: CRUD and specialized analytical queries for AcademicCredentialRepository.
# ==============================================================================


@pytest.mark.integration
def test_academic_credential_repository_crud_and_queries(
    seeded_session: DatabaseSessionManager,
    golden_audit: AuditStamp,
    valid_repo_id: RepositoryID,
    sample_individual_id: IndividualID,
    sample_location_id: LocationID,
) -> None:
    """Verify AcademicCredentialRepository CRUD and specialized query methods."""
    repo = AcademicCredentialRepository(session_manager=seeded_session)
    cred = AcademicCredentialRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000041"),
        source_urn=SourceURN("URN:SRC:1874:US_PA:EDU_041"),
        record_type=SourceRecordType.DIPLOMA,
        description="Bachelor of Arts Diploma",
        repository_id=valid_repo_id,
        audit=golden_audit,
        institution_name_raw="Dickinson College",
        subject_name_raw="John Lehman",
        date_issued_or_published=EventDate.from_dict("1874-06-25"),
        education_level=EducationLevel.COLL,
        institution_location_id=sample_location_id,
        subject_id=sample_individual_id,
        degree_or_credential="Bachelor of Arts",
        graduation_year=1874,
    )

    repo.upsert(cred)
    assert repo.get_or_raise(cred.source_id) == cred
    assert len(repo.find_by_subject("IND-000001")) == 1
    assert len(repo.find_by_institution_location("LOC-000001")) == 1
    assert len(repo.find_by_graduation_year(1874)) == 1
    assert len(repo.find_by_issued_year_range(1870, 1875)) == 1
    assert len(repo.find_by_issued_year_range(1880, 1885)) == 0


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Non-matching graduation year and location filters return empty lists.
# ==============================================================================


@pytest.mark.integration
@pytest.mark.regression
def test_education_repository_empty_query_results(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify Education repository filters return empty lists for non-matching values."""
    repo = AcademicCredentialRepository(session_manager=seeded_session)
    assert repo.find_by_graduation_year(1650) == []
    assert repo.find_by_institution_location("LOC-999999") == []


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Missing SourceID lookups raise RecordNotFoundError.
# ==============================================================================


@pytest.mark.integration
@pytest.mark.regression
def test_education_repository_missing_id_raises_record_not_found(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify get_or_raise raises RecordNotFoundError on unknown Education SourceIDs."""
    with pytest.raises(RecordNotFoundError):
        AcademicCredentialRepository(session_manager=seeded_session).get_or_raise(
            "00000000-0000-4000-8000-999999999999"
        )


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: Placeholder group for integration parity.
# ==============================================================================


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Placeholder group for invariant parity.
# ==============================================================================
