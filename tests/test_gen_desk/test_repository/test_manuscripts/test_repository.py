"""Path: tests/test_gen_desk/test_repository/test_manuscripts/test_repository.py

Unit, integration, and regression tests for Manuscripts domain SQLite repositories.

Operational Role:
    1:1 verification suite for src/gda/repository/manuscripts/repository.py.
    Validates CRUD and specialized analytical queries across
    FamilyBibleRepository and NarrativeManuscriptRepository.
"""

from __future__ import annotations

import pytest

import gen_desk.repository.manuscripts.repository as ms_repo_mod
from gen_desk.core.enums.core import FactType
from gen_desk.core.enums.sources import SourceRecordType
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.id import IndividualID, LocationID, RepositoryID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.source.manuscripts.bible import (
    BibleRegisterEntry,
    FamilyBibleRecord,
)
from gen_desk.model.source.manuscripts.narrative import NarrativeManuscriptRecord
from gen_desk.repository.errors import RecordNotFoundError
from gen_desk.repository.manuscripts.repository import (
    FamilyBibleRepository,
    NarrativeManuscriptRepository,
)

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest and table name wiring smoke checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_manuscripts_repositories_dunder_all_and_table_names(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify gda.repository.manuscripts.repository.__all__ and table name bindings."""
    assert ms_repo_mod.__all__ == sorted(ms_repo_mod.__all__)
    assert (
        FamilyBibleRepository(session_manager=seeded_session).table_name
        == "manuscripts_family_bibles"
    )
    assert (
        NarrativeManuscriptRepository(session_manager=seeded_session).table_name
        == "manuscripts_narratives"
    )


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: CRUD and specialized analytical queries across Manuscripts repositories.
# ==============================================================================


@pytest.mark.integration
def test_manuscripts_repositories_crud_and_queries(
    seeded_session: DatabaseSessionManager,
    golden_audit: AuditStamp,
    valid_repo_id: RepositoryID,
    sample_individual_id: IndividualID,
    sample_location_id: LocationID,
) -> None:
    """Verify FamilyBibleRepository and NarrativeManuscriptRepository CRUD and queries."""
    bible_repo = FamilyBibleRepository(session_manager=seeded_session)
    narr_repo = NarrativeManuscriptRepository(session_manager=seeded_session)

    bible = FamilyBibleRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000042"),
        source_urn=SourceURN("URN:SRC:1850:US_PA:BIB_042"),
        record_type=SourceRecordType.BIBLE_RECORD,
        description="Lehman Family Bible",
        repository_id=valid_repo_id,
        audit=golden_audit,
        family_surname="Lehman",
        original_owner_id=sample_individual_id,
        entries=(
            BibleRegisterEntry(
                line_number=1,
                event_type=FactType.BIRTH,
                subject_name_raw="John Lehman",
                subject_id=sample_individual_id,
            ),
        ),
    )
    bible_repo.upsert(bible)
    assert bible_repo.get_or_raise(bible.source_id) == bible
    assert len(bible_repo.find_by_family_surname("Lehman")) == 1
    assert len(bible_repo.find_by_original_owner("IND-000001")) == 1

    narr = NarrativeManuscriptRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000043"),
        source_urn=SourceURN("URN:SRC:1863:US_PA:NAR_043"),
        record_type=SourceRecordType.PERSONAL_LETTER,
        description="Civil War Letter",
        repository_id=valid_repo_id,
        audit=golden_audit,
        title_or_subject="Camp near Falmouth Letter",
        author_or_sender_id=sample_individual_id,
        recipient_id=IndividualID("IND-000002"),
        origin_place_id=sample_location_id,
        date_written_or_published=EventDate.from_dict("1863-01-18"),
    )
    narr_repo.upsert(narr)
    assert narr_repo.get_or_raise(narr.source_id) == narr
    assert len(narr_repo.find_by_author("IND-000001")) == 1
    assert len(narr_repo.find_by_recipient("IND-000002")) == 1
    assert len(narr_repo.find_by_origin_place("LOC-000001")) == 1
    assert len(narr_repo.find_by_written_year_range(1860, 1865)) == 1
    assert len(narr_repo.find_by_written_year_range(1870, 1880)) == 0


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Non-matching surname and year range queries return empty lists.
# ==============================================================================


@pytest.mark.integration
@pytest.mark.regression
def test_manuscripts_repositories_empty_query_results(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify Manuscripts repository filters return empty lists for non-matching values."""
    assert FamilyBibleRepository(session_manager=seeded_session).find_by_family_surname("Zzz") == []
    assert (
        NarrativeManuscriptRepository(session_manager=seeded_session).find_by_written_year_range(
            1650, 1660
        )
        == []
    )


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Missing SourceID lookups raise RecordNotFoundError.
# ==============================================================================


@pytest.mark.integration
@pytest.mark.regression
def test_manuscripts_repositories_missing_id_raises_record_not_found(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify get_or_raise raises RecordNotFoundError on unknown Manuscripts SourceIDs."""
    with pytest.raises(RecordNotFoundError):
        FamilyBibleRepository(session_manager=seeded_session).get_or_raise(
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
