"""Path: tests/test_gen_desk/test_repository/test_other/test_repository.py

Unit, integration, and regression tests for OtherMiscellaneousRepository.

Operational Role:
    1:1 verification suite for src/gda/repository/other/repository.py.
    Validates CRUD and specialized analytical queries for
    OtherMiscellaneousRecord sources.
"""

from __future__ import annotations

import pytest

import gen_desk.repository.other.repository as other_repo_mod
from gen_desk.core.enums.sources import SourceRecordType
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.id import LocationID, RepositoryID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.source.other.miscellaneous import OtherMiscellaneousRecord
from gen_desk.repository.errors import RecordNotFoundError
from gen_desk.repository.other.repository import OtherMiscellaneousRepository

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest and table name wiring smoke checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_other_repository_dunder_all_and_table_name(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify gda.repository.other.repository.__all__ and table name binding."""
    assert other_repo_mod.__all__ == sorted(other_repo_mod.__all__)
    assert (
        OtherMiscellaneousRepository(session_manager=seeded_session).table_name
        == "other_miscellaneous_records"
    )


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: CRUD and specialized analytical queries for OtherMiscellaneousRepository.
# ==============================================================================


@pytest.mark.integration
def test_other_miscellaneous_repository_crud_and_queries(
    seeded_session: DatabaseSessionManager,
    golden_audit: AuditStamp,
    valid_repo_id: RepositoryID,
    sample_location_id: LocationID,
) -> None:
    """Verify OtherMiscellaneousRepository CRUD and specialized query methods."""
    repo = OtherMiscellaneousRepository(session_manager=seeded_session)
    misc = OtherMiscellaneousRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000046"),
        source_urn=SourceURN("URN:SRC:1892:US_PA:MSC_046"),
        record_type=SourceRecordType.RECEIPT,
        description="Blacksmith Receipt",
        repository_id=valid_repo_id,
        audit=golden_audit,
        item_date=EventDate.from_dict("1892-07-14"),
        organization_or_entity_name="Lehman Blacksmithing",
        organization_location_id=sample_location_id,
    )

    repo.upsert(misc)
    assert repo.get_or_raise(misc.source_id) == misc
    assert len(repo.find_by_organization_location("LOC-000001")) == 1
    assert len(repo.find_by_item_year_range(1890, 1895)) == 1
    assert len(repo.find_by_item_year_range(1900, 1905)) == 0


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Non-matching organization location filter returns an empty list.
# ==============================================================================


@pytest.mark.integration
@pytest.mark.regression
def test_other_repository_empty_query_results(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify OtherMiscellaneousRepository filters return empty lists for unknown locations."""
    assert (
        OtherMiscellaneousRepository(session_manager=seeded_session).find_by_organization_location(
            "LOC-999999"
        )
        == []
    )


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Missing SourceID lookups raise RecordNotFoundError.
# ==============================================================================


@pytest.mark.integration
@pytest.mark.regression
def test_other_repository_missing_id_raises_record_not_found(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify get_or_raise raises RecordNotFoundError on unknown Other SourceIDs."""
    with pytest.raises(RecordNotFoundError):
        OtherMiscellaneousRepository(session_manager=seeded_session).get_or_raise(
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
