"""Path: tests/test_gen_desk/test_repository/test_probate/test_repository.py

Unit, integration, and regression tests for Probate domain SQLite repositories.

Operational Role:
    1:1 verification suite for src/gda/repository/probate/repository.py.
    Validates CRUD and specialized analytical queries across
    ProbateRepository and EstateInventoryRepository.
"""

from __future__ import annotations

import pytest

import gen_desk.repository.probate.repository as probate_repo_mod
from gen_desk.core.enums.probate import (
    BequestType,
    EstatePropertyCategory,
    ProbateLedgerEntryKind,
)
from gen_desk.core.enums.sources import SourceRecordType
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import (
    IndividualID,
    LocationID,
    RepositoryID,
    SourceID,
)
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.source.probate.inventory import (
    EstateInventoryRecord,
    InventoryLineItem,
    ProbateLedgerEntry,
)
from gen_desk.model.source.probate.will import ProbateRecord, WillBequest
from gen_desk.repository.errors import RecordNotFoundError
from gen_desk.repository.probate.repository import (
    EstateInventoryRepository,
    ProbateRepository,
)

__version__ = "1.0.1+build.1"


def _audit() -> AuditStamp:
    ts = IsoTimestamp("2026-01-01T00:00:00Z")
    return AuditStamp(created_at=ts, updated_at=ts)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest and table name wiring smoke checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_probate_repositories_dunder_all_and_table_names(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify gda.repository.probate.repository.__all__ and table name bindings."""
    assert probate_repo_mod.__all__ == sorted(probate_repo_mod.__all__)
    assert ProbateRepository(session_manager=seeded_session).table_name == "probate_wills"
    assert (
        EstateInventoryRepository(session_manager=seeded_session).table_name
        == "probate_inventories"
    )


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: CRUD and specialized analytical queries across Probate repositories.
# ==============================================================================


@pytest.mark.integration
def test_probate_and_inventory_repositories_crud_and_queries(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify ProbateRepository and EstateInventoryRepository CRUD and specialized queries."""
    prob_repo = ProbateRepository(session_manager=seeded_session)
    inv_repo = EstateInventoryRepository(session_manager=seeded_session)

    will = ProbateRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000021"),
        source_urn=SourceURN("URN:SRC:1874:US_PA:WILL_021"),
        record_type=SourceRecordType.LAST_WILL_AND_TESTAMENT,
        description="Last Will and Testament of John Lehman",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        court_name="Cumberland County Orphans' Court",
        filing_locator="Will Book P, Page 112",
        decedent_name_raw="John Lehman",
        court_location_id=LocationID("LOC-000001"),
        estate_file_number="EST-1874-19",
        decedent_id=IndividualID("IND-000001"),
        date_written=EventDate.from_dict("1873-11-04"),
        date_probated=EventDate.from_dict("1874-05-12"),
        bequests=(
            WillBequest(
                item_number=1,
                beneficiary_name_raw="Mary Lehman",
                property_or_amount_raw="Homestead farm",
                beneficiary_id=IndividualID("IND-000002"),
                bequest_type=BequestType.REAL_ESTATE,
            ),
        ),
    )

    prob_repo.upsert(will)
    assert prob_repo.get_or_raise(will.source_id) == will
    assert len(prob_repo.find_by_decedent("IND-000001")) == 1
    assert len(prob_repo.find_by_court_location("LOC-000001")) == 1
    assert len(prob_repo.find_by_estate_file_number("EST-1874-19")) == 1
    assert len(prob_repo.find_by_probated_year_range(1870, 1875)) == 1
    assert len(prob_repo.find_by_probated_year_range(1880, 1890)) == 0

    inv = EstateInventoryRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000022"),
        source_urn=SourceURN("URN:SRC:1874:US_PA:INV_022"),
        record_type=SourceRecordType.ESTATE_INVENTORY,
        description="Inventory of John Lehman Estate",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        court_name="Cumberland County Orphans' Court",
        filing_locator="Inventory File 1874-19",
        decedent_name_raw="John Lehman",
        court_location_id=LocationID("LOC-000001"),
        estate_file_number="EST-1874-19",
        decedent_id=IndividualID("IND-000001"),
        parent_probate_source_id=will.source_id,
        date_appraised_or_accounted=EventDate.from_dict("1874-06-01"),
        total_appraised_value_numeric=1450.50,
        items=(
            InventoryLineItem(
                line_number=1,
                item_description_raw="Two bay mares",
                property_category=EstatePropertyCategory.LIVESTOCK,
                appraised_value_numeric=220.0,
            ),
        ),
        ledger_entries=(
            ProbateLedgerEntry(
                line_number=1,
                party_name_raw="Dr. Samuel Brandt",
                entry_kind=ProbateLedgerEntryKind.DEBT_PAID,
                amount_numeric=18.50,
            ),
        ),
    )

    inv_repo.upsert(inv)
    assert inv_repo.get_or_raise(inv.source_id) == inv
    assert len(inv_repo.find_by_decedent("IND-000001")) == 1
    assert len(inv_repo.find_by_parent_probate_source(will.source_id)) == 1
    assert len(inv_repo.find_by_court_location("LOC-000001")) == 1
    assert len(inv_repo.find_by_year_range(1870, 1875)) == 1


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Non-matching estate file number and year range queries return empty lists.
# ==============================================================================


@pytest.mark.integration
@pytest.mark.regression
def test_probate_repositories_empty_query_results(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify Probate repository filters return empty lists for non-matching values."""
    assert (
        ProbateRepository(session_manager=seeded_session).find_by_estate_file_number("NONE") == []
    )
    assert (
        EstateInventoryRepository(session_manager=seeded_session).find_by_year_range(1650, 1660)
        == []
    )


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Missing SourceID lookups raise RecordNotFoundError.
# ==============================================================================


@pytest.mark.integration
@pytest.mark.regression
def test_probate_repositories_missing_id_raises_record_not_found(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify get_or_raise raises RecordNotFoundError on unknown Probate SourceIDs."""
    with pytest.raises(RecordNotFoundError):
        ProbateRepository(session_manager=seeded_session).get_or_raise(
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
