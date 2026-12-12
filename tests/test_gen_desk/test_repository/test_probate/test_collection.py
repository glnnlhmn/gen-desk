"""Path: tests/test_gen_desk/test_repository/test_probate/test_collection.py

Unit and integration tests for Probate domain collections.

Operational Role:
    1:1 verification suite for src/gda/repository/probate/collection.py.
    Validates secondary index buckets, in-memory edit re-indexing, and
    GDAJsonIO export/import round-trips across ProbateCollection and
    EstateInventoryCollection.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

import gen_desk.repository.probate.collection as probate_coll_mod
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
from gen_desk.model.source.probate.inventory import EstateInventoryRecord
from gen_desk.model.source.probate.will import ProbateRecord
from gen_desk.repository.probate.collection import (
    EstateInventoryCollection,
    ProbateCollection,
)

__version__ = "1.0.1+build.1"


def _audit() -> AuditStamp:
    ts = IsoTimestamp("2026-01-01T00:00:00Z")
    return AuditStamp(created_at=ts, updated_at=ts)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest and empty collection initialization smoke checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_probate_collections_dunder_all_and_init(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify gda.repository.probate.collection.__all__ and empty collection init."""
    assert probate_coll_mod.__all__ == sorted(probate_coll_mod.__all__)
    assert len(ProbateCollection.from_database(seeded_session)) == 0
    assert len(EstateInventoryCollection.from_database(seeded_session)) == 0


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Secondary index buckets and edit re-indexing for Probate collections.
# ==============================================================================


@pytest.mark.unit
def test_probate_collections_indexing_and_edit(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify secondary index buckets and edit() re-indexing for Probate collections."""
    # 1. ProbateCollection
    prob_coll = ProbateCollection(
        repository=ProbateCollection.from_database(seeded_session).repository
    )
    will = ProbateRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000121"),
        source_urn=SourceURN("URN:SRC:1874:US_PA:WILL_121"),
        record_type=SourceRecordType.LAST_WILL_AND_TESTAMENT,
        description="Will of John Lehman",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        court_name="Orphans' Court",
        filing_locator="Book P, p. 112",
        decedent_name_raw="John Lehman",
        decedent_id=IndividualID("IND-000001"),
        court_location_id=LocationID("LOC-000001"),
        date_probated=EventDate.from_dict("1874-05-12"),
    )
    prob_coll.add(will)
    assert len(prob_coll.find_by_decedent("IND-000001")) == 1
    assert len(prob_coll.find_by_court_location("LOC-000001")) == 1
    prob_coll.edit(will.source_id, decedent_id=None, court_location_id=None)
    assert len(prob_coll.find_by_decedent("IND-000001")) == 0
    assert len(prob_coll.find_by_court_location("LOC-000001")) == 0
    prob_coll.edit(will.source_id, description="Will None Branch")
    prob_coll.add(
        dataclasses.replace(
            will,
            source_id=SourceID("00000000-0000-4000-8000-000000000321"),
            source_urn=SourceURN("URN:SRC:1874:US_PA:WILL_321"),
            decedent_id=None,
            court_location_id=None,
        )
    )
    assert len(prob_coll) == 2

    # 2. EstateInventoryCollection
    inv_coll = EstateInventoryCollection(
        repository=EstateInventoryCollection.from_database(seeded_session).repository
    )
    inv = EstateInventoryRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000122"),
        source_urn=SourceURN("URN:SRC:1874:US_PA:INV_122"),
        record_type=SourceRecordType.ESTATE_INVENTORY,
        description="Inventory of John Lehman",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        court_name="Orphans' Court",
        filing_locator="Inv 1874-19",
        decedent_name_raw="John Lehman",
        decedent_id=IndividualID("IND-000001"),
        parent_probate_source_id=will.source_id,
    )
    inv_coll.add(inv)
    assert len(inv_coll.find_by_decedent("IND-000001")) == 1
    assert len(inv_coll.find_by_parent_probate_source(will.source_id)) == 1
    inv_coll.edit(
        inv.source_id,
        decedent_id=None,
        parent_probate_source_id=None,
    )
    assert len(inv_coll.find_by_decedent("IND-000001")) == 0
    assert len(inv_coll.find_by_parent_probate_source(will.source_id)) == 0
    inv_coll.edit(inv.source_id, description="Inventory None Branch")
    inv_coll.add(
        dataclasses.replace(
            inv,
            source_id=SourceID("00000000-0000-4000-8000-000000000322"),
            source_urn=SourceURN("URN:SRC:1874:US_PA:INV_322"),
            decedent_id=None,
            parent_probate_source_id=None,
        )
    )
    assert len(inv_coll) == 2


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
# Note: JSON export/import round-trips for Probate collections.
# ==============================================================================


@pytest.mark.integration
def test_probate_collections_json_export_import_roundtrip(
    seeded_session: DatabaseSessionManager,
    tmp_path: Path,
) -> None:
    """Verify GDAJsonIO export and import round-trips for Probate collections."""
    prob_coll = ProbateCollection.from_database(seeded_session)
    will = ProbateRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000121"),
        source_urn=SourceURN("URN:SRC:1874:US_PA:WILL_121"),
        record_type=SourceRecordType.LAST_WILL_AND_TESTAMENT,
        description="Will of John Lehman",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        court_name="Orphans' Court",
        filing_locator="Book P, p. 112",
        decedent_name_raw="John Lehman",
        decedent_id=IndividualID("IND-000001"),
        court_location_id=LocationID("LOC-000001"),
        date_probated=EventDate.from_dict("1874-05-12"),
    )
    prob_coll.add(will)
    p_will = tmp_path / "will.json"
    assert prob_coll.export_file(p_will) == 1
    assert ProbateCollection().import_file(p_will) == 1

    inv_coll = EstateInventoryCollection.from_database(seeded_session)
    inv_coll.add(
        EstateInventoryRecord(
            source_id=SourceID("00000000-0000-4000-8000-000000000122"),
            source_urn=SourceURN("URN:SRC:1874:US_PA:INV_122"),
            record_type=SourceRecordType.ESTATE_INVENTORY,
            description="Inventory of John Lehman",
            repository_id=RepositoryID("REP-000001"),
            audit=_audit(),
            court_name="Orphans' Court",
            filing_locator="Inv 1874-19",
            decedent_name_raw="John Lehman",
            decedent_id=IndividualID("IND-000001"),
            parent_probate_source_id=will.source_id,
        )
    )
    p_inv = tmp_path / "inv.json"
    assert inv_coll.export_file(p_inv) == 1
    assert EstateInventoryCollection().import_file(p_inv) == 1


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Placeholder group for invariant parity.
# ==============================================================================
