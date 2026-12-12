"""Path: tests/test_gen_desk/test_repository/test_other/test_collection.py

Unit and integration tests for OtherMiscellaneousCollection.

Operational Role:
    1:1 verification suite for src/gda/repository/other/collection.py.
    Validates secondary index buckets, in-memory edit re-indexing, and
    GDAJsonIO export/import round-trips for OtherMiscellaneousRecord sources.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

import gen_desk.repository.other.collection as other_coll_mod
from gen_desk.core.enums.sources import SourceRecordType
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.id import LocationID, RepositoryID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.source.other.miscellaneous import OtherMiscellaneousRecord
from gen_desk.repository.other.collection import OtherMiscellaneousCollection

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest and empty collection initialization smoke checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_other_collection_dunder_all_and_init(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify gda.repository.other.collection.__all__ and empty collection init."""
    assert other_coll_mod.__all__ == sorted(other_coll_mod.__all__)
    assert len(OtherMiscellaneousCollection.from_database(seeded_session)) == 0


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Secondary index buckets and edit re-indexing for OtherMiscellaneousCollection.
# ==============================================================================


@pytest.mark.unit
def test_other_miscellaneous_collection_indexing_and_edit(
    seeded_session: DatabaseSessionManager,
    golden_audit: AuditStamp,
    valid_repo_id: RepositoryID,
    sample_location_id: LocationID,
) -> None:
    """Verify secondary index buckets and edit() re-indexing for OtherMiscellaneousCollection."""
    coll = OtherMiscellaneousCollection(
        repository=OtherMiscellaneousCollection.from_database(seeded_session).repository
    )
    misc = OtherMiscellaneousRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000146"),
        source_urn=SourceURN("URN:SRC:1892:US_PA:MSC_146"),
        record_type=SourceRecordType.RECEIPT,
        description="Receipt",
        repository_id=valid_repo_id,
        audit=golden_audit,
        item_date=EventDate.from_dict("1892-07-14"),
        organization_location_id=sample_location_id,
    )
    coll.add(misc)
    assert len(coll.find_by_organization_location("LOC-000001")) == 1

    coll.edit(misc.source_id, organization_location_id=None)
    assert len(coll.find_by_organization_location("LOC-000001")) == 0
    coll.edit(misc.source_id, description="Misc None Branch")
    coll.add(
        dataclasses.replace(
            misc,
            source_id=SourceID("00000000-0000-4000-8000-000000000346"),
            source_urn=SourceURN("URN:SRC:1892:US_PA:MSC_346"),
            organization_location_id=None,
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
# Note: JSON export/import round-trips for OtherMiscellaneousCollection.
# ==============================================================================


@pytest.mark.integration
def test_other_miscellaneous_collection_json_export_import_roundtrip(
    seeded_session: DatabaseSessionManager,
    golden_audit: AuditStamp,
    valid_repo_id: RepositoryID,
    sample_location_id: LocationID,
    tmp_path: Path,
) -> None:
    """Verify GDAJsonIO export and import round-trips for OtherMiscellaneousCollection."""
    coll = OtherMiscellaneousCollection.from_database(seeded_session)
    coll.add(
        OtherMiscellaneousRecord(
            source_id=SourceID("00000000-0000-4000-8000-000000000146"),
            source_urn=SourceURN("URN:SRC:1892:US_PA:MSC_146"),
            record_type=SourceRecordType.RECEIPT,
            description="Receipt",
            repository_id=valid_repo_id,
            audit=golden_audit,
            item_date=EventDate.from_dict("1892-07-14"),
            organization_location_id=sample_location_id,
        )
    )
    p_msc = tmp_path / "misc.json"
    assert coll.export_file(p_msc) == 1
    assert OtherMiscellaneousCollection().import_file(p_msc) == 1


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Placeholder group for invariant parity.
# ==============================================================================
