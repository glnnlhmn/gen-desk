"""Path: tests/test_gen_desk/test_repository/test_collection.py

Unit, integration, and regression tests for BaseSourceCollection.

Operational Role:
    1:1 verification suite for src/gda/repository/collection.py and
    _collection_io.py. Validates O(1) ID/URN lookup, in-memory editing via
    dataclasses.replace, graveyard/tombstone lifecycle, multi-hop supersession
    chains and cycle detection, SQLite synchronization, and GDAJsonIO I/O.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

import gen_desk.repository.collection as coll_mod
from gen_desk.core.enums.core import Sex
from gen_desk.core.enums.sources import SourceRecordType
from gen_desk.core.enums.vital import BirthPlurality
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.io.json import GDAJsonIO
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import IndividualID, LocationID, RepositoryID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.vital.birth import BirthRecord
from gen_desk.repository.errors import (
    DuplicateRecordError,
    RecordNotFoundError,
    RepositoryError,
)
from gen_desk.repository.vital.collection import BirthCollection

__version__ = "1.0.1+build.1"


def _audit() -> AuditStamp:
    ts = IsoTimestamp("2026-01-01T00:00:00Z")
    return AuditStamp(created_at=ts, updated_at=ts)


def _make_birth(
    idx: int,
    urn_suffix: str | None = None,
    loc: str | None = "LOC-000001",
) -> BirthRecord:
    sfx = urn_suffix or f"BIR{idx:03d}"
    return BirthRecord(
        source_id=SourceID(f"00000000-0000-4000-8000-{idx:012d}"),
        source_urn=SourceURN(f"URN:SRC:1852:US_PA:{sfx}"),
        record_type=SourceRecordType.BIRTH_CERTIFICATE,
        description=f"Birth {idx}",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        child_name_raw="John Lehman",
        date_of_birth=EventDate.from_dict("1852-01-03"),
        place_of_birth_raw="Carlisle, PA",
        child_id=IndividualID("IND-000001") if loc else None,
        place_of_birth_id=LocationID(loc) if loc else None,
        sex=Sex.MALE,
        plurality=BirthPlurality.SINGLE,
        is_stillborn=False,
    )


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest and empty collection initialization smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_base_source_collection_dunder_all_and_init(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify gda.repository.collection.__all__ and empty collection properties."""
    assert coll_mod.__all__ == sorted(coll_mod.__all__)

    class _BoundBirthCollection(BirthCollection):
        def _create_default_repository(self, session_manager=None):
            return super()._create_default_repository(session_manager or seeded_session)

    bound = _BoundBirthCollection.from_database()
    assert len(bound) == 0

    coll = BirthCollection.from_database(session_manager=seeded_session)
    assert len(coll) == 0
    assert coll.table_name == "vital_births"
    assert coll.repository.table_name == "vital_births"
    assert coll.is_dirty is False


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Add, lookup by SourceID/UUID/URN, in-place edit(), and secondary re-indexing.
# ==============================================================================


@pytest.mark.unit
def test_base_source_collection_add_lookup_and_edit(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify add, O(1) lookup by SourceID/UUID/URN, dirty tracking, and edit re-indexing."""
    coll = BirthCollection(repository=BirthCollection.from_database(seeded_session).repository)
    b1 = _make_birth(1)
    b2 = _make_birth(2)
    b3_minimal = _make_birth(3, loc=None)

    coll.add(b1)
    coll.add(b2)
    coll.add(b3_minimal)
    assert len(coll) == 3
    assert len(list(coll)) == 3
    assert coll.is_dirty is True
    assert len(coll.dirty_records()) == 3
    assert coll.dirty_entities() == coll.dirty_records()
    assert len(coll.find_by_child("IND-000001")) == 2
    assert len(coll._records_for_ids([b1.source_id])) == 1

    # Lookup by SourceID, UUID string, URN, and non-matching types
    assert b1.source_id in coll
    assert b1.source_id.value in coll
    assert str(b1.source_urn.value) in coll
    assert 12345 not in coll
    assert "not-a-uuid" not in coll
    assert "00000000-0000-4000-8000-999999999999" not in coll
    assert coll[b1.source_id] == b1
    assert coll[str(b1.source_urn.value)] == b1
    assert coll.get(b1.source_id) == b1
    assert coll.get("missing") is None
    assert coll.get_any(SourceID("00000000-0000-4000-8000-999999999999")) is None
    assert coll.get_any("missing") is None

    # Edit record & verify re-indexing + audit touch
    edited_b1 = coll.edit(
        b1.source_id,
        description="Updated Birth 1",
        place_of_birth_id=LocationID("LOC-000002"),
    )
    assert edited_b1.description == "Updated Birth 1"
    assert len(coll.find_by_location("LOC-000001")) == 1
    assert len(coll.find_by_location("LOC-000002")) == 1

    custom_audit = _audit()
    coll.edit(b1.source_id, audit=custom_audit)
    assert coll[b1.source_id].audit == custom_audit


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Multi-hop supersession chains (GAP-03) and URN collision on undelete (RARE-04).
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_graveyard_multi_hop_supersession_and_undelete_urn_guard(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify multi-hop resolve_active chains (GAP-03) and URN collision on undelete (RARE-04)."""
    coll = BirthCollection(repository=BirthCollection.from_database(seeded_session).repository)
    b1 = _make_birth(1)
    b2 = _make_birth(2)
    b3 = _make_birth(3, loc=None)
    coll.add(b1)
    coll.add(b2)
    coll.add(b3)

    # Retire b1 -> b2, then b2 -> b3 (2-hop supersession chain)
    retired_b1 = coll.soft_delete(
        b1.source_id,
        reason="Superseded by v2",
        superseded_by=b2.source_id,
        deprecated_at="2026-02-01T00:00:00Z",
    )
    assert retired_b1.tombstone is not None and retired_b1.tombstone.is_deprecated
    assert len(coll) == 2
    assert b1.source_id not in coll
    assert b1.source_id.value not in coll
    assert str(b1.source_urn.value) not in coll
    assert coll.get_any(b1.source_id) == retired_b1
    assert coll.get_any(b1.source_id.value) == retired_b1
    assert coll.get_any(str(b1.source_urn.value)) == retired_b1
    assert coll.get_any("URN:SRC:1852:US_PA:NONEXISTENT") is None

    coll.soft_delete(
        b2.source_id,
        reason="Superseded by v3",
        superseded_by=b3.source_id,
        deprecated_at=IsoTimestamp("2026-02-02T00:00:00Z"),
    )
    assert len(coll.find_tombstoned()) == 2
    assert coll.resolve_active(b1.source_id) == coll[b3.source_id]

    # Edit a record that is already tombstoned
    coll.edit(b1.source_id, description="Still Tombstoned")

    # URN collision guard when restoring a tombstoned record (RARE-04)
    b_dup_urn = _make_birth(4, urn_suffix="BIR001")
    coll.add(b_dup_urn)
    with pytest.raises(RepositoryError, match="already claimed"):
        coll.undelete(b1.source_id)

    coll.edit(b_dup_urn.source_id, source_urn=SourceURN("URN:SRC:1852:US_PA:BIR004"))
    coll.soft_delete(b_dup_urn.source_id)
    restored_b1 = coll.restore(b1.source_id)
    assert restored_b1.tombstone is not None and not restored_b1.tombstone.is_deprecated

    # Adding an already-tombstoned record directly
    b5_tomb = dataclasses.replace(
        _make_birth(5),
        tombstone=Tombstone[SourceID](
            is_deprecated=True,
            deprecated_at=IsoTimestamp("2026-02-01T00:00:00Z"),
        ),
    )
    coll.add(b5_tomb)
    assert b5_tomb.source_id not in coll


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Duplicate ID/URN, primary key mutation, cycle detection, and bad JSON payloads.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_collection_validation_and_supersession_cycle_errors(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify DuplicateRecordError, RecordNotFoundError, cycle detection, and tombstone guards."""
    coll = BirthCollection(repository=BirthCollection.from_database(seeded_session).repository)
    b1 = _make_birth(1)
    b2 = _make_birth(2)
    b3 = _make_birth(3, loc=None)
    coll.add(b1)
    coll.add(b2)
    coll.add(b3)

    with pytest.raises(RecordNotFoundError):
        _ = coll["00000000-0000-4000-8000-999999999999"]
    with pytest.raises(DuplicateRecordError):
        coll.add(b1)
    with pytest.raises(DuplicateRecordError):
        coll.add(_make_birth(99, urn_suffix="BIR001"))

    with pytest.raises(RecordNotFoundError):
        coll.edit("00000000-0000-4000-8000-999999999999", description="Missing")
    with pytest.raises(RepositoryError, match="Cannot mutate primary key"):
        coll.edit(b1.source_id, source_id=b2.source_id)
    with pytest.raises(RecordNotFoundError):
        coll.update(_make_birth(99))
    with pytest.raises(DuplicateRecordError):
        coll.edit(b1.source_id, source_urn=b2.source_urn)

    ok, msg = coll.can_tombstone("00000000-0000-4000-8000-999999999999")
    assert not ok and "does not exist" in (msg or "")
    ok, msg = coll.can_tombstone(b1.source_id, superseded_by=b1.source_id)
    assert not ok and "cannot be the record itself" in (msg or "")
    ok, msg = coll.can_tombstone(
        b1.source_id,
        superseded_by="00000000-0000-4000-8000-999999999999",
    )
    assert not ok and "does not exist" in (msg or "")

    with pytest.raises(RepositoryError, match="reason cannot be empty"):
        coll.soft_delete(b1.source_id, reason=" ")

    coll.soft_delete(b1.source_id, superseded_by=b2.source_id)
    with pytest.raises(RepositoryError, match="already tombstoned"):
        coll.soft_delete(b1.source_id)
    ok, msg = coll.can_tombstone(b2.source_id, superseded_by=b1.source_id)
    assert not ok and "itself tombstoned" in (msg or "")

    coll.soft_delete(b3.source_id)
    with pytest.raises(RepositoryError, match="without a replacement"):
        coll.resolve_active(b3.source_id)
    with pytest.raises(RecordNotFoundError):
        coll.resolve_active("00000000-0000-4000-8000-999999999999")

    cycle_tomb = Tombstone[SourceID](
        is_deprecated=True,
        deprecated_at=IsoTimestamp("2026-02-01T00:00:00Z"),
        superseded_by=b1.source_id,
    )
    coll.edit(b2.source_id, tombstone=cycle_tomb)
    with pytest.raises(RepositoryError, match="Supersession cycle"):
        coll.resolve_active(b1.source_id)

    ok, _ = coll.can_undelete("00000000-0000-4000-8000-999999999999")
    assert not ok
    coll.undelete(b2.source_id)
    with pytest.raises(RepositoryError, match="not tombstoned"):
        coll.restore(b2.source_id)


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: SQLite save_to_db/load_from_db/refresh and GDAJsonIO export/import round-trips.
# ==============================================================================


@pytest.mark.integration
def test_collection_db_sync_and_json_export_import(
    seeded_session: DatabaseSessionManager,
    tmp_path: Path,
) -> None:
    """Verify save_to_db, load_from_db, refresh, and GDAJsonIO export/import round-trips."""
    coll = BirthCollection.from_database(session_manager=seeded_session)
    b1 = _make_birth(1)
    b2 = _make_birth(2)
    b3 = dataclasses.replace(
        _make_birth(3, loc=None),
        tombstone=Tombstone[SourceID](
            is_deprecated=True,
            deprecated_at=IsoTimestamp("2026-02-01T00:00:00Z"),
        ),
    )
    coll.add(b1)
    coll.add(b2)
    coll.add(b3)

    assert coll.save_to_db(session_manager=seeded_session, dirty_only=True) == 3
    assert coll.is_dirty is False
    assert coll.save_to_db() == 3

    reloaded = BirthCollection.from_database(session_manager=seeded_session)
    assert reloaded.load_from_db(session_manager=seeded_session) == 3
    assert reloaded.refresh() == 3

    json_path = tmp_path / "births_export.json"
    assert reloaded.export_file(json_path, include_graveyard=True) == 3
    active_only_path = tmp_path / "births_active.json"
    assert (
        reloaded.export_file(
            active_only_path,
            include_graveyard=False,
            create_backup=False,
        )
        == 2
    )

    fresh_coll = BirthCollection(repository=reloaded.repository)
    assert fresh_coll.import_file(json_path, mark_dirty=False) == 3
    assert fresh_coll.is_dirty is False
    assert fresh_coll.import_file(active_only_path, mark_dirty=False) == 2
    assert fresh_coll.is_dirty is False
    assert fresh_coll.import_file(json_path, mark_dirty=True) == 3
    assert fresh_coll.is_dirty is True

    bad_json = tmp_path / "bad.json"
    GDAJsonIO.write(bad_json, {"invalid": True})
    with pytest.raises(RepositoryError, match="Invalid source export payload"):
        fresh_coll.import_file(bad_json)


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Placeholder group for invariant parity.
# ==============================================================================
