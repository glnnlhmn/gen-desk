"""Path: tests/test_gen_desk/test_repository/test_education/test_collection.py

Unit and integration tests for AcademicCredentialCollection.

Operational Role:
    1:1 verification suite for src/gda/repository/education/collection.py.
    Validates secondary index buckets, in-memory edit re-indexing, and
    GDAJsonIO export/import round-trips for AcademicCredentialRecord sources.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

import gen_desk.repository.education.collection as edu_coll_mod
from gen_desk.core.enums.sources import SourceRecordType
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.id import IndividualID, LocationID, RepositoryID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.source.education.credential import AcademicCredentialRecord
from gen_desk.repository.education.collection import AcademicCredentialCollection

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest and empty collection initialization smoke checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_education_collection_dunder_all_and_init(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify gda.repository.education.collection.__all__ and empty collection init."""
    assert edu_coll_mod.__all__ == sorted(edu_coll_mod.__all__)
    assert len(AcademicCredentialCollection.from_database(seeded_session)) == 0


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Secondary index buckets and edit re-indexing for AcademicCredentialCollection.
# ==============================================================================


@pytest.mark.unit
def test_academic_credential_collection_indexing_and_edit(
    seeded_session: DatabaseSessionManager,
    golden_audit: AuditStamp,
    valid_repo_id: RepositoryID,
    sample_individual_id: IndividualID,
    sample_location_id: LocationID,
) -> None:
    """Verify secondary index buckets and edit() re-indexing for AcademicCredentialCollection."""
    coll = AcademicCredentialCollection(
        repository=AcademicCredentialCollection.from_database(seeded_session).repository
    )
    cred = AcademicCredentialRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000141"),
        source_urn=SourceURN("URN:SRC:1874:US_PA:EDU_141"),
        record_type=SourceRecordType.DIPLOMA,
        description="Diploma",
        repository_id=valid_repo_id,
        audit=golden_audit,
        institution_name_raw="Dickinson College",
        subject_name_raw="John Lehman",
        date_issued_or_published=EventDate.from_dict("1874-06-25"),
        institution_location_id=sample_location_id,
        subject_id=sample_individual_id,
    )
    coll.add(cred)
    assert len(coll.find_by_subject("IND-000001")) == 1
    assert len(coll.find_by_institution_location("LOC-000001")) == 1

    coll.edit(
        cred.source_id,
        subject_id=None,
        institution_location_id=None,
    )
    assert len(coll.find_by_subject("IND-000001")) == 0
    assert len(coll.find_by_institution_location("LOC-000001")) == 0
    coll.edit(cred.source_id, description="Edu None Branch")
    coll.add(
        dataclasses.replace(
            cred,
            source_id=SourceID("00000000-0000-4000-8000-000000000341"),
            source_urn=SourceURN("URN:SRC:1874:US_PA:EDU_341"),
            subject_id=None,
            institution_location_id=None,
        )
    )
    assert len(coll) == 2


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Placeholder group for boundary parity.
# ==============================================================================


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Placeholder group for negative parity.
# ==============================================================================


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: JSON export/import round-trips for AcademicCredentialCollection.
# ==============================================================================


@pytest.mark.integration
def test_academic_credential_collection_json_export_import_roundtrip(
    seeded_session: DatabaseSessionManager,
    golden_audit: AuditStamp,
    valid_repo_id: RepositoryID,
    sample_individual_id: IndividualID,
    sample_location_id: LocationID,
    tmp_path: Path,
) -> None:
    """Verify GDAJsonIO export and import round-trips for AcademicCredentialCollection."""
    coll = AcademicCredentialCollection.from_database(seeded_session)
    coll.add(
        AcademicCredentialRecord(
            source_id=SourceID("00000000-0000-4000-8000-000000000141"),
            source_urn=SourceURN("URN:SRC:1874:US_PA:EDU_141"),
            record_type=SourceRecordType.DIPLOMA,
            description="Diploma",
            repository_id=valid_repo_id,
            audit=golden_audit,
            institution_name_raw="Dickinson College",
            subject_name_raw="John Lehman",
            date_issued_or_published=EventDate.from_dict("1874-06-25"),
            institution_location_id=sample_location_id,
            subject_id=sample_individual_id,
        )
    )
    p_edu = tmp_path / "edu.json"
    assert coll.export_file(p_edu) == 1
    assert AcademicCredentialCollection().import_file(p_edu) == 1


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Placeholder group for invariant parity.
# ==============================================================================
